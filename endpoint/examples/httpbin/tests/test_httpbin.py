"""Covers the HTTPX transports end to end, over a real loopback socket.

Each contract runs in both execution modes. `Drive` hides the difference:
it opens the `httpbin` example's blocking or awaited client and returns
the value either way.
"""
from __future__ import annotations
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
import asyncio
import logging
import time

import httpx2
import pytest

from endpoint import (
    ResponseDecodingError,
    EndpointTimeoutError,
    AuthenticationError,
    InternalServerError,
    DeadlineExceededError,
    ApiKeyAuth,
    HTTPStatusError,
    TransportError,
    RequestOptions,
    NotFoundError,
    RetryPolicy,
    MemoryCache,
    BearerAuth,
    BasicAuth,
)
from endpoint.transports import (
    AsyncHTTPXTransport,
    HTTPXTransport,
)
from endpoint.twin import main as twin
from httpbin import AsyncHTTPBin, HTTPBin
from loopback import LoopbackServer


type Drive = Callable[..., Any]


@pytest.fixture(scope="module")
def server() -> Iterator[LoopbackServer]:
    with LoopbackServer() as first, LoopbackServer() as second:
        first.other = second.url
        yield first


@pytest.fixture(params=["sync", "async"])
def drive(request: pytest.FixtureRequest, server: LoopbackServer) -> Drive:
    """Return a runner taking a call on a client, and client settings."""
    def run(call: Callable[[Any], Any], **settings: Any) -> Any:
        settings = {"host": server.url, "timeout": 5.0, **settings}
        if request.param == "sync":
            with HTTPBin(**settings) as api:
                return call(api)

        async def go() -> Any:
            async with AsyncHTTPBin(**settings) as api:
                return await call(api)
        return asyncio.run(go())

    return run


# ── Request Construction ─────────────────────────────────────────────────────

@pytest.mark.parametrize("method", ["post", "put", "patch"])
def test_a_body_arrives_as_json(drive, method):
    echo = drive(lambda api: getattr(api.inspect, method)({"a": [1, None]}))
    assert echo["method"] == method.upper()
    assert echo["json"] == {"a": [1, None]}


def test_get_delete_and_head(drive):
    assert drive(lambda api: api.inspect.get())["method"] == "GET"
    assert drive(lambda api: api.inspect.delete())["method"] == "DELETE"
    head = drive(lambda api: api.inspect.head())
    assert (head.status_code, head.content) == (200, b"")


def test_query_text_survives_the_wire(drive):
    text = "a&b=c d+é/%20?#"
    echo = drive(lambda api: api.inspect.get(tags=["x", "y z"], text=text))
    assert echo["args"] == {"tag": ["x", "y z"], "text": text}


def test_headers_in_both_directions(drive):
    echo = drive(lambda api: api.inspect.get(x_trace="t-1"))
    sent = {name.lower(): value for name, value in echo["headers"].items()}
    assert sent["x-trace"] == "t-1"
    head = drive(lambda api: api.inspect.head())
    assert head.headers["x-served-by"] == "loopback"


def test_form_and_multipart_bodies(drive):
    form = drive(lambda api: api.inspect.form({"a": "1 & 2", "b": {"c": "é"}}))
    assert form["form"] == {"a": "1 & 2", "b[c]": "é"}
    sent = drive(lambda api: api.inspect.upload(
        {"note": "n", "file": ("a.txt", b"contents", "text/plain")},
    ))
    assert sent["files"] == {"file": "contents"}
    assert sent["form"] == {"note": "n"}


# ── Response Processing ──────────────────────────────────────────────────────

def test_binary_text_xml_and_compressed_bodies(drive):
    assert drive(lambda api: api.bodies.binary(300)) == bytes(
        i % 256 for i in range(300)
    )
    assert drive(lambda api: api.bodies.text()) == "Disallow: /deny\n"
    xml = drive(lambda api: api.bodies.xml())
    first, second = xml.pop("slide")
    assert xml == {
        "title":  "Sample Slide Show",
        "date":   "Date of publication",
        "author": "Yours Truly",
    }
    assert first == {"type": "all", "title": "Wake up to WonderWidgets!"}
    assert second["item"] == [
        {"em": "WonderWidgets", "text": "Why WonderWidgets are great"},
        "",
        {"em": "buys", "text": "Who buys WonderWidgets"},
    ]
    result = drive(lambda api: api.bodies.gzip())
    assert result.value == {"gzipped": True}


def test_an_empty_response(drive):
    reply = drive(lambda api: api.behaviour.status(204))
    assert reply.is_empty
    nothing = drive(lambda api: api.request("GET", "/status/204", dict))
    assert nothing is None


def test_a_malformed_body_is_a_decoding_error(drive):
    with pytest.raises(ResponseDecodingError):
        drive(lambda api: api.request("GET", "/malformed", dict))


@pytest.mark.parametrize("path", ["/truncated", "/dropped"])
def test_a_connection_lost_midway_is_a_transport_error(drive, path):
    with pytest.raises(TransportError) as caught:
        drive(lambda api: api.request("GET", path, bytes))
    assert isinstance(caught.value.__cause__, httpx2.HTTPError)


def test_a_refused_connection_is_a_transport_error(drive):
    with pytest.raises(TransportError):
        drive(lambda api: api.request("GET", "http://127.0.0.1:9/", bytes))


# ── Statuses, Redirects And Authentication ───────────────────────────────────

@pytest.mark.parametrize("status, error", [
    (404, NotFoundError), (418, HTTPStatusError), (500, InternalServerError),
])
def test_a_status_becomes_its_exception(drive, status, error):
    with pytest.raises(error) as caught:
        drive(lambda api: api.behaviour.status(status))
    assert caught.value.status_code == status


def test_redirects_are_followed_up_to_the_ceiling(drive):
    assert drive(lambda api: api.behaviour.redirect(5))["method"] == "GET"
    with pytest.raises(HTTPStatusError):
        drive(lambda api: api.behaviour.redirect(6))


def test_a_303_turns_a_post_into_a_get(drive):
    echo = drive(lambda api: api.request(
        "POST", "/see-other", dict, body={"a": 1},
    ))
    assert (echo["method"], echo["data"]) == ("GET", "")


@pytest.mark.parametrize("auth", [
    BearerAuth("secret"), ApiKeyAuth("secret", "X-Key"),
    ApiKeyAuth("secret", "key", "query"),
])
def test_credentials_stop_at_another_origin(drive, auth):
    echo = drive(
        lambda api: api.request("GET", "/elsewhere", dict), auth=auth,
    )
    assert "secret" not in str(echo)


@pytest.mark.parametrize("call", [
    lambda api: api.inspect.get(text="PRIVATE"),
    lambda api: api.bodies.stream(10),
], ids=["whole", "stream"])
def test_no_logger_shows_a_query_or_a_password(drive, server, caplog, call):
    """Captured at the root, so loggers beneath HTTPX are included."""
    with caplog.at_level(logging.DEBUG):
        drive(
            lambda api: call(api),
            auth = ApiKeyAuth("SECRETKEY", "api_key", "query"),
            host = server.url.replace("//", "//user:PASSWORD@"),
        )
    for secret in ("SECRETKEY", "PRIVATE", "PASSWORD"):
        assert secret not in caplog.text
    shown = [r.getMessage() for r in caplog.records if r.name == "httpx2"]
    [sent] = [line for line in shown if line.startswith("HTTP Request")]
    assert "200" in sent


def test_another_use_of_httpx_logs_as_before(server, caplog):
    with caplog.at_level(logging.INFO, logger="httpx2"):
        with HTTPBin(host=server.url) as api:
            api.inspect.get(text="hidden")
            httpx2.get(f"{server.url}/get?text=shown")
    assert "text=shown" in caplog.text
    assert "hidden" not in caplog.text


def test_authentication_challenges(drive):
    passed = drive(
        lambda api: api.behaviour.basic_auth("u", "p"),
        auth=BasicAuth("u", "p"),
    )
    assert passed == {"authenticated": True, "user": "u"}
    token = drive(lambda api: api.behaviour.bearer(), auth=BearerAuth("t"))
    assert token["token"] == "t"
    with pytest.raises(AuthenticationError) as caught:
        drive(lambda api: api.behaviour.bearer())
    challenge = caught.value.response.headers["www-authenticate"]
    assert challenge.startswith("Bearer")


# ── Timeouts, Retries And Caching ────────────────────────────────────────────

def test_an_attempt_times_out(drive):
    options = RequestOptions(timeout=0.1)
    with pytest.raises(EndpointTimeoutError):
        drive(lambda api: api.behaviour.delay(3, options=options))


def test_a_deadline_covers_every_attempt(drive):
    started = time.monotonic()
    with pytest.raises(DeadlineExceededError):
        drive(
            lambda api: api.behaviour.delay(3),
            deadline = 0.3,
            retry    = RetryPolicy(max_attempts=50, base_delay=0.01),
        )
    assert time.monotonic() - started < 2


def test_a_flaky_read_is_retried(drive, server, request):
    path = f"/flaky/{request.node.callspec.id}"
    echo = drive(
        lambda api: api.request("GET", path, dict),
        retry=RetryPolicy(base_delay=0.0),
    )
    assert echo["method"] == "GET"
    assert server.requests.count(("GET", path)) == 3


def test_a_mutation_is_not_retried(drive, server, request):
    path = f"/flaky/post-{request.node.callspec.id}"
    with pytest.raises(InternalServerError):
        drive(
            lambda api: api.request("POST", path, dict, body={}),
            retry=RetryPolicy(base_delay=0.0),
        )
    assert server.requests.count(("POST", path)) == 1


# ── Connections ──────────────────────────────────────────────────────────────

def test_a_cached_body_is_revalidated(drive, server):
    before = server.requests.count(("GET", "/cache"))
    cache  = MemoryCache()
    for _ in range(2):
        body = drive(lambda api: api.request("GET", "/cache", dict), cache=cache)
        assert body == {"cached": True}
    assert server.requests.count(("GET", "/cache")) - before == 2


def test_a_stream_read_partly_releases_its_connection(server):
    limits = httpx2.Limits(max_connections=1)
    with (
        httpx2.Client(limits=limits, timeout=2.0) as session,
        HTTPBin(host=server.url, transport=HTTPXTransport(session)) as api,
    ):
        for _ in range(3):
            with api.bodies.stream(500_000) as stream:
                assert next(iter(stream))
        assert api.inspect.get()["method"] == "GET"


def test_an_awaited_stream_releases_its_connection(server):
    async def go() -> None:
        limits    = httpx2.Limits(max_connections=1)
        session   = httpx2.AsyncClient(limits=limits, timeout=2.0)
        transport = AsyncHTTPXTransport(session)
        async with AsyncHTTPBin(host=server.url, transport=transport) as api:
            for _ in range(3):
                async with await api.bodies.stream(500_000) as stream:
                    async for chunk in stream:
                        assert chunk
                        break
            whole = await (await api.bodies.stream(70_000)).read()
            assert len(whole.content) == 70_000
        await session.aclose()
    asyncio.run(go())


def test_cancelling_a_call_releases_its_connection(server):
    async def go() -> None:
        limits  = httpx2.Limits(max_connections=1)
        session = httpx2.AsyncClient(limits=limits, timeout=2.0)
        async with AsyncHTTPBin(
            host=server.url, transport=AsyncHTTPXTransport(session),
        ) as api:
            task = asyncio.create_task(api.behaviour.delay(3))
            await asyncio.sleep(0.1)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert (await api.inspect.get())["method"] == "GET"
        await session.aclose()
    asyncio.run(go())


def test_one_connection_serves_many_calls(server):
    before = server.connections
    with HTTPBin(host=server.url) as api:
        for _ in range(5):
            api.inspect.get()
    assert server.connections - before == 1


def test_one_connection_serves_many_awaited_calls(server):
    async def go() -> None:
        async with AsyncHTTPBin(host=server.url) as api:
            for _ in range(5):
                await api.inspect.get()

    before = server.connections
    asyncio.run(go())
    assert server.connections - before == 1


def test_a_borrowed_session_is_left_open(server):
    session = httpx2.Client()
    HTTPBin(host=server.url, transport=HTTPXTransport(session)).close()
    assert not session.is_closed
    session.close()


def test_a_borrowed_awaited_session_is_left_open(server):
    async def go() -> None:
        session   = httpx2.AsyncClient()
        transport = AsyncHTTPXTransport(session)
        async with AsyncHTTPBin(host=server.url, transport=transport):
            pass
        assert not session.is_closed
        await session.aclose()
    asyncio.run(go())


# ── Generated Twins ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", ["github", "httpbin", "minecraft"])
def test_a_blocking_twin_matches_its_source(name):
    folder = Path(__file__).parents[2] / name
    source, target = str(folder / "aio.py"), str(folder / "client.py")
    assert twin(["--check", source, target]) == 0
