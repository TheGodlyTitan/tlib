"""Covers the engine every call runs through, in both execution modes.

Retries, redirects, deadlines, caching, streaming and the request hook.
Each mode-sensitive rule runs through `call`, which drives a blocking or
an awaited client over the same scripted answers.
"""
from __future__ import annotations
from typing import Annotated, Any, Optional
from dataclasses import dataclass, replace
from fractions import Fraction
from decimal import Decimal
from enum import Enum, auto
import asyncio
import pickle
import copy
import io

import httpx2
import pytest

from endpoint import (
    DeadlineExceededError,
    RequestValidationError,
    RequestEncodingError,
    ResponseDecodingError,
    EndpointTimeoutError,
    InternalServerError,
    ConfigurationError,
    HTTPStatusError,
    AsyncResource,
    DefinitionError,
    HTTPXTransport,
    AsyncHTTPXTransport,
    RateLimitError,
    RequestOptions,
    TransportError,
    NotFoundError,
    MemoryCache,
    RetryBudget,
    RetryPolicy,
    AsyncClient,
    AsyncStream,
    ApiKeyAuth,
    BearerAuth,
    Resource,
    mount,
    operation,
    HTTPMethod,
    Response,
    Request,
    Client,
    Result,
    Header,
    Stream,
    Body,
)
from endpoint.engine import requests
from endpoint.testing import AsyncMockTransport, MockTransport, Route

from library import BLOCKING


HOST = "https://api.test"
FAST = RetryPolicy(base_delay=0.0)


class Items(Resource[dict]):
    PATH = "/items"

    @operation(HTTPMethod.GET, "/{item_id}")
    def get(
        self,
        item_id: int,
        options: RequestOptions | None = None,
    ) -> dict[str, Any]: ...

    @operation(HTTPMethod.POST, "/")
    def add(
        self,
        body:    dict[str, Any],
        options: RequestOptions | None = None,
    ) -> dict[str, Any]: ...

    @operation(HTTPMethod.POST, "/safe", retry=True)
    def add_safely(self, body: dict[str, Any]) -> dict[str, Any]: ...

    @operation(HTTPMethod.GET, "/once", retry=False)
    def get_once(self) -> dict[str, Any]: ...

    @operation(HTTPMethod.PUT, "/file")
    def upload(
        self,
        body: Annotated[Any, Body(media_type="multipart/form-data")],
    ) -> dict[str, Any]: ...

    @operation(HTTPMethod.GET, "/raw")
    def raw(self) -> Stream: ...

    @operation(HTTPMethod.GET, "/{item_id}")
    def full(self, item_id: int) -> Result[dict[str, Any]]: ...

    @operation(HTTPMethod.GET, "/zip", media_type="application/zip")
    def archive(self) -> bytes: ...

    @operation(HTTPMethod.GET, "/zip", media_type="application/zip")
    def export(self) -> Stream: ...

    @operation(
        HTTPMethod.GET,
        "/beta",
        media_type = "application/json",
        headers    = {"accept": "application/vnd.x+json", "Prefer": "wait"},
    )
    def beta(
        self,
        prefer:  Annotated[str | None, Header()] = None,
        options: RequestOptions | None           = None,
    ) -> dict[str, Any]: ...


class AsyncItems(AsyncResource[dict]):
    PATH = "/items"

    @operation(HTTPMethod.GET, "/{item_id}")
    def get(
        self,
        item_id: int,
        options: RequestOptions | None = None,
    ) -> dict[str, Any]: ...

    @operation(HTTPMethod.POST, "/")
    def add(self, body: dict[str, Any]) -> dict[str, Any]: ...

    @operation(HTTPMethod.GET, "/raw")
    def raw(self) -> AsyncStream: ...

    @operation(HTTPMethod.GET, "/zip", media_type="application/zip")
    def export(self) -> AsyncStream: ...

    @operation(
        HTTPMethod.GET,
        "/beta",
        media_type = "application/json",
        headers    = {"accept": "application/vnd.x+json", "Prefer": "wait"},
    )
    def beta(
        self,
        prefer:  Annotated[str | None, Header()] = None,
        options: RequestOptions | None           = None,
    ) -> dict[str, Any]: ...


class Api(Client):
    HOST = HOST

    @mount()
    def items(self) -> Items: ...


class AsyncApi(AsyncClient):
    HOST = HOST

    @mount()
    def items(self) -> AsyncItems: ...


class Following(Api):
    MAX_REDIRECTS = 3


class AsyncFollowing(AsyncApi):
    MAX_REDIRECTS = 3


class Keyed(Api):
    IDEMPOTENCY_HEADER = "Idempotency-Key"


TWINS = {Api: AsyncApi, Following: AsyncFollowing}

OK   = Route.json("GET", "/items/1", {"id": 1})
BUSY = Route.json("GET", "/items/1", {}, 503)


@pytest.fixture(params=["blocking", "awaited"])
def call(request):
    """Return a runner giving ``(result, transport)`` for one call."""
    def runner(kind, answers, operate, routes=(), **options):
        if request.param == "blocking":
            transport = MockTransport(routes)
            transport.script(*answers)
            return operate(kind(transport=transport, **options)), transport

        transport = AsyncMockTransport(routes)
        transport.script(*answers)
        client = TWINS[kind](transport=transport, **options)

        async def go():
            return await operate(client)

        return asyncio.run(go()), transport
    return runner


def get_one(client):
    return client.items.get(1)


# ── Retries ──────────────────────────────────────────────────────────────────

def test_nothing_is_retried_without_a_policy(call):
    with pytest.raises(InternalServerError):
        call(Api, [BUSY, OK], get_one)


def test_a_retryable_status_is_repeated(call):
    result, transport = call(Api, [BUSY, BUSY, OK], get_one, retry=FAST)
    assert result == {"id": 1}
    assert len(transport.calls) == 3


def test_a_dropped_connection_is_repeated(call):
    dropped = TransportError("reset")
    result, transport = call(Api, [dropped, OK], get_one, retry=FAST)
    assert result == {"id": 1}
    assert len(transport.calls) == 2


def test_the_last_failure_is_what_the_caller_sees(call):
    with pytest.raises(InternalServerError):
        call(Api, [BUSY, BUSY, BUSY, OK], get_one, retry=FAST)


def test_a_client_error_is_not_repeated():
    transport = MockTransport([Route.json("GET", "/items/1", {}, 404)])
    with pytest.raises(NotFoundError):
        Api(transport=transport, retry=FAST).items.get(1)
    assert len(transport.calls) == 1


def test_a_mutation_is_never_repeated_on_its_own():
    """The first attempt may have been applied before the reply was lost."""
    for failure in (Route.json("POST", "/items", {}, 503), None):
        transport = MockTransport([Route.json("POST", "/items", {}, 503)])
        if failure is None:
            transport.script(
                EndpointTimeoutError("slow"),
                Route.json("POST", "/items", {}),
            )
        with pytest.raises((InternalServerError, EndpointTimeoutError)):
            Api(transport=transport, retry=FAST).items.add({})
        assert len(transport.calls) == 1


def test_a_declaration_can_allow_or_forbid_a_retry():
    transport = MockTransport()
    transport.script(
        Route.json("POST", "/items/safe", {}, 503),
        Route.json("POST", "/items/safe", {"ok": True}),
        Route.json("GET", "/items/once", {}, 503),
    )
    api = Api(transport=transport, retry=FAST)
    assert api.items.add_safely({}) == {"ok": True}
    with pytest.raises(InternalServerError):
        api.items.get_once()
    assert transport.paths().count("/items/once") == 1


def test_an_open_file_is_not_sent_twice():
    """The first attempt leaves it read to the end."""
    transport = MockTransport([Route.json("PUT", "/items/file", {}, 503)])
    api       = Api(transport=transport, retry=FAST)

    with pytest.raises(InternalServerError):
        api.items.upload(io.BytesIO(b"data"))
    assert len(transport.calls) == 1

    with pytest.raises(InternalServerError):
        api.items.upload({"file": ("a.txt", b"data", "text/plain")})
    assert len(transport.calls) == 4


def test_retry_after_sets_the_wait(clock):
    limited   = Route.json("GET", "/items/1", {}, 429, {"Retry-After": "7"})
    transport = MockTransport()
    transport.script(limited, OK)
    assert Api(transport=transport, retry=FAST).items.get(1) == {"id": 1}
    assert clock.waits == [7.0]


def test_a_retry_after_past_the_limit_ends_the_call(clock):
    limited   = Route.json("GET", "/items/1", {}, 429, {"Retry-After": "900"})
    transport = MockTransport([limited])
    with pytest.raises(RateLimitError) as caught:
        Api(transport=transport, retry=FAST).items.get(1)
    assert caught.value.retry_after == 900
    assert clock.waits == []


def test_backoff_doubles_up_to_its_ceiling():
    policy = RetryPolicy(max_attempts=9, base_delay=1.0, max_delay=5.0)
    for attempt, ceiling in ((1, 1.0), (2, 2.0), (3, 4.0), (4, 5.0)):
        waits = [policy.next_delay(attempt, None) for _ in range(200)]
        assert 0 <= min(waits) and max(waits) <= ceiling
        assert max(waits) > ceiling / 2
    assert policy.next_delay(9, None) is None


def test_a_wait_is_drawn_from_zero_up(monkeypatch):
    monkeypatch.setattr("endpoint.retry.policy.uniform", lambda low, high: low)
    assert RetryPolicy(base_delay=1.0).next_delay(2, None) == 0


def test_a_spent_budget_stops_retries_across_calls():
    budget    = RetryBudget(capacity=1, refill=0.5)
    policy    = RetryPolicy(base_delay=0.0, budget=budget)
    transport = MockTransport([BUSY])
    api       = Api(transport=transport, retry=policy)

    for expected in (2, 3):
        with pytest.raises(InternalServerError):
            api.items.get(1)
        assert len(transport.calls) == expected

    transport.add(OK)
    api.items.get(1)
    api.items.get(1)
    assert budget.tokens == 1


@pytest.mark.parametrize("value", [
    "nan", "inf", "-1", "soon", "", "Wed, 99 Oct 2026 07:28:00 GMT",
])
def test_an_unusable_retry_after_reads_as_absent(value):
    assert Response(429, {"retry-after": value}).retry_after is None


def test_cancelling_a_call_does_not_retry_it():
    class Hanging(AsyncMockTransport):
        async def send(self, request: Request) -> Response:
            self.record(request)
            await asyncio.sleep(60)
            raise AssertionError("not reached")

    transport = Hanging()

    async def go():
        client = AsyncApi(transport=transport, retry=FAST)
        task   = asyncio.create_task(client.items.get(1))
        await asyncio.sleep(0.01)
        task.cancel()
        await task

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(go())
    assert len(transport.calls) == 1


# ── Deadlines ────────────────────────────────────────────────────────────────

def test_a_deadline_caps_the_timeout_of_each_attempt(clock):
    transport = MockTransport([OK])
    api       = Api(transport=transport, timeout=30, deadline=5)
    api.items.get(1)
    assert transport.last.timeout == 5
    api.items.get(1, options=RequestOptions(timeout=2))
    assert transport.last.timeout == 2


def test_a_wait_that_would_pass_the_deadline_is_not_made(clock):
    limited   = Route.json("GET", "/items/1", {}, 429, {"Retry-After": "7"})
    transport = MockTransport([limited])
    api       = Api(transport=transport, retry=FAST, deadline=5)
    with pytest.raises(RateLimitError):
        api.items.get(1)
    assert clock.waits == []


def test_running_out_of_time_raises_the_deadline_error(call):
    slow = EndpointTimeoutError("slow")
    with pytest.raises(DeadlineExceededError) as caught:
        call(Api, [slow, OK], get_one, deadline=5)
    assert isinstance(caught.value.__cause__, EndpointTimeoutError)


def rejected_stream(mode, clock, error, waited, **settings):
    """Raise what reading a 500 stream's body raises, `waited` seconds in."""
    def fail():
        clock.now += waited
        raise error("stalled")

    class Body(httpx2.SyncByteStream):
        def __iter__(self):
            fail()
            yield b""

    class AsyncBody(httpx2.AsyncByteStream):
        async def __aiter__(self):
            fail()
            yield b""

    if mode is BLOCKING:
        session: Any = httpx2.Client(transport=httpx2.MockTransport(
            lambda request: httpx2.Response(500, stream=Body())))
        transport: Any = HTTPXTransport(session)
    else:
        session   = httpx2.AsyncClient(transport=httpx2.MockTransport(
            lambda request: httpx2.Response(500, stream=AsyncBody())))
        transport = AsyncHTTPXTransport(session)
    library = mode.library(transport, settings)
    mode.run(lambda: library.request("GET", "/x", mode.stream))


@pytest.mark.parametrize("error, waited", [
    (httpx2.ReadTimeout, 0),    # The deadline cut the attempt short.
    (httpx2.ReadError,   6),    # The deadline passed while it was read.
])
def test_a_deadline_covers_the_body_of_a_rejected_stream(
    mode, clock, error, waited,
):
    with pytest.raises(DeadlineExceededError) as caught:
        rejected_stream(mode, clock, error, waited, deadline=5)
    assert isinstance(caught.value.__cause__, TransportError)


@pytest.mark.parametrize("settings", [{}, {"timeout": 2, "deadline": 5}])
def test_a_rejected_streams_own_timeout_is_not_the_deadline(
    mode, clock, settings,
):
    with pytest.raises(EndpointTimeoutError):
        rejected_stream(mode, clock, httpx2.ReadTimeout, 0, **settings)


# ── Redirects ────────────────────────────────────────────────────────────────

def moved(location, status=302, method="GET", path="/items/1"):
    return Route(method, path, status, headers={"Location": location})


def test_a_redirect_is_not_followed_by_default(call):
    with pytest.raises(HTTPStatusError) as caught:
        call(Api, [moved("/items/2")], get_one)
    assert caught.value.status_code == 302


def test_a_redirect_on_the_same_origin_keeps_credentials(call):
    result, transport = call(
        Following,
        [moved("/new?a=1")],
        get_one,
        routes = [Route.json("GET", "/new", {"id": 9})],
        auth   = BearerAuth("secret"),
    )
    assert result == {"id": 9}
    assert transport.last.query_map == {"a": ["1"]}
    assert transport.last.headers["Authorization"] == "Bearer secret"


@pytest.mark.parametrize("target", [
    "https://cdn.test/new",
    "http://api.test/new",
    "//api.test:8443/new",
])
def test_a_redirect_off_the_origin_drops_every_credential(call, target):
    result, transport = call(
        Following,
        [moved(target)],
        get_one,
        routes  = [Route.json("GET", "/new", {"id": 9})],
        auth    = ApiKeyAuth("secret", name="X-Custom-Key"),
        headers = {"Cookie": "session=secret", "X-Plain": "kept"},
    )
    assert result == {"id": 9}
    assert "secret" not in str(transport.last.headers)
    assert transport.last.headers["X-Plain"] == "kept"


@pytest.mark.parametrize("target, kept", [
    ("/new", True), ("https://api.test:443/new", True),
    ("https://cdn.test/new", False), ("http://api.test/new", False),
    ("https://api.test:8443/new", False),
])
@pytest.mark.parametrize("name", ["Host", "host"])
def test_a_redirect_off_the_origin_drops_the_host_header(
    call, target, kept, name,
):
    _, transport = call(
        Following,
        [moved(target)],
        get_one,
        routes  = [Route.json("GET", "/new", {})],
        headers = {name: "site.test", "X-Plain": "kept"},
    )
    assert transport.calls[0].headers[name] == "site.test"
    assert (name in transport.last.headers) is kept
    assert transport.last.headers["X-Plain"] == "kept"


def test_another_origin_gets_no_default_query_or_client_credential():
    transport = MockTransport([Route.json("GET", "/y", {})])
    api       = Client(
        host      = HOST,
        transport = transport,
        params    = {"api_key": "secret"},
        headers   = {"Authorization": "secret"},
    )
    api.request("GET", "https://other.test/y", dict)
    assert transport.last.query == ()
    assert "Authorization" not in transport.last.headers


def test_a_redirect_back_home_stays_unsigned(call):
    """Another host chose that URL, so it does not get the credential."""
    _, transport = call(
        Following,
        [moved("https://evil.test/hop"),
         moved("https://api.test/items/9", path="/hop")],
        get_one,
        routes = [Route.json("GET", "/items/9", {})],
        auth   = BearerAuth("secret"),
    )
    assert transport.last.url == "https://api.test/items/9"
    assert "Authorization" not in transport.last.headers


def test_an_endless_redirect_ends(call):
    with pytest.raises(HTTPStatusError):
        call(Following, [], get_one, routes=[moved("/items/1")])


def test_only_a_303_redirects_a_mutation():
    for status in (301, 302, 307, 308):
        transport = MockTransport([
            moved("/items/1", status, "POST", "/items"), OK,
        ])
        with pytest.raises(HTTPStatusError):
            Following(transport=transport).items.add({"a": 1})
        assert len(transport.calls) == 1

    transport = MockTransport([moved("/items/1", 303, "POST", "/items"), OK])
    assert Following(transport=transport).items.add({"a": 1}) == {"id": 1}
    assert transport.last.method  == "GET"
    assert transport.last.content is None
    assert "Content-Type" not in transport.last.headers


@pytest.mark.parametrize("target", [
    "https://other.test:notaport/", "//other.test:8.0/", "https://[::1]:x/",
])
def test_a_port_that_is_no_number_is_not_followed(mode, target):
    """The POST was sent, so it is not reported as never sent."""
    transport = mode.mock(Route("POST", "/x", 303, headers={"Location": target}))
    library   = mode.library(transport, {}, MAX_REDIRECTS=1)
    with pytest.raises(HTTPStatusError) as caught:
        mode.run(lambda: library.request("POST", "/x", dict))
    assert caught.value.status_code == 303
    assert len(transport.calls) == 1


@pytest.mark.parametrize("target", [
    "https://1.2.3.999/x", "https://[v1.a]/x", "//u:p@1.2.3.999:8443/x",
])
def test_an_ip_address_that_cannot_exist_is_not_followed(mode, target):
    """The server chose it, so it is not the caller's request that is wrong."""
    transport = mode.mock(Route("GET", "/x", 302, headers={"Location": target}))
    library   = mode.library(transport, {}, MAX_REDIRECTS=1)
    with pytest.raises(HTTPStatusError) as caught:
        mode.run(lambda: library.request("GET", "/x", dict))
    assert caught.value.status_code == 302
    assert len(transport.calls) == 1


@pytest.mark.parametrize("host", ["[::1]", "[fe80::1%25eth0]", "1.2.3.4", "1.2.3"])
def test_an_ip_address_the_transport_can_read_is_followed(mode, host):
    transport = mode.mock(
        Route("GET", "/x", 302, headers={"Location": f"https://{host}/y"}),
        routes=[Route.json("GET", "/y", {})],
    )
    library = mode.library(transport, {}, MAX_REDIRECTS=1)
    assert mode.run(lambda: library.request("GET", "/x", dict)) == {}


@pytest.mark.parametrize("port", ["", ":8443", ":+80", ": 80"])
def test_a_port_the_transport_can_read_is_followed(mode, port):
    target    = f"https://u:p@other.test{port}/y"
    transport = mode.mock(
        Route("GET", "/x", 302, headers={"Location": target}),
        routes=[Route.json("GET", "/y", {})],
    )
    library = mode.library(transport, {}, MAX_REDIRECTS=1)
    assert mode.run(lambda: library.request("GET", "/x", dict)) == {}


def test_a_303_drops_the_query_and_the_upload(mode):
    transport = mode.mock(
        Route("POST", "/books", 303, headers={"Location": "https://cdn.test/x"}),
        routes=[Route.json("GET", "/x", {})],
    )
    library = mode.library(transport, MAX_REDIRECTS=1)
    mode.run(lambda: library.request(
        "POST", "/books", dict, params={"q": "1"}, body={"a": b"x"},
        media_type="multipart/form-data",
    ))
    assert (transport.calls[0].query, transport.calls[0].files is None) == (
        (("q", "1"),), False,
    )
    assert (transport.calls[1].query, transport.calls[1].files) == ((), None)


def redirected_headers(mode, method, status, headers):
    """Return the headers sent after a redirect answered a `method`."""
    transport = mode.mock(
        Route(method, "/x", status, headers={"Location": "/y"}),
        routes=[Route.json("GET", "/y", {})],
    )
    library = mode.library(transport, MAX_REDIRECTS=1)
    mode.run(lambda: library.request(
        method, "/x", dict, headers=headers, body=b"12345",
        media_type="text/plain",
    ))
    return dict(transport.last.headers)


def test_a_303_drops_the_length_of_the_body_it_drops(mode):
    sent = redirected_headers(mode, "POST", 303, {
        "Content-Length":    "5",
        "transfer-encoding": "chunked",
        "Content-MD5":       "gnzLDuqKcGxMNKFokfhOew==",
        "Content-Digest":    "sha-256=:x:",
        "X-Team":            "a",
        "Content-Team":      "b",
    })
    assert sent == {"X-Team": "a", "Content-Team": "b"}


@pytest.mark.parametrize("name", [
    "Content-Encoding", "Content-Language", "content-location",
])
def test_a_303_drops_what_describes_the_body_it_drops(mode, name):
    sent = redirected_headers(mode, "POST", 303, {name: "x", "X-Team": "a"})
    assert sent == {"X-Team": "a"}
    kept = redirected_headers(mode, "GET", 303, {name: "x"})
    assert kept == {"Content-Type": "text/plain", name: "x"}


@pytest.mark.parametrize("status", [302, 303])
def test_a_redirected_get_keeps_its_body_and_the_headers_about_it(mode, status):
    headers = {"Content-Length": "5", "Content-Encoding": "identity"}
    sent    = redirected_headers(mode, "GET", status, headers)
    assert sent == {"Content-Type": "text/plain", **headers}


class ReadOnce:
    """A reader with no `seek`, as a wrapper around a download may be."""

    def __init__(self):
        self.read = io.BytesIO(b"DATA").read


class Unseekable(io.BytesIO):
    """A reader whose `seek` cannot be used, as a socket's file is."""

    def seekable(self):
        return False


class Rewindable(ReadOnce):
    """A reader that has `seek` and does not say whether it works."""

    def seek(self, offset):
        self.__init__()


@pytest.mark.parametrize("file, followed", [
    (ReadOnce, False),
    (Unseekable, False),
    (lambda: ("a.txt", ReadOnce(), "text/plain"), False),
    (lambda: [b"x", ReadOnce()], False),
    (Rewindable, True),
    (lambda: io.BytesIO(b"DATA"), True),
    (lambda: ("a.txt", io.BytesIO(b"DATA")), True),
    (lambda: b"DATA", True),
    (lambda: "text", True),
])
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_an_upload_that_reads_once_is_not_sent_to_a_redirect(
    mode, method, file, followed,
):
    transport = mode.mock(
        Route(method, "/x", 302, headers={"Location": "/y"}),
        routes=[Route(method, "/y")],
    )
    library = mode.library(transport, MAX_REDIRECTS=1)

    def send():
        return library.request(
            method, "/x", Response, body={"file": file()},
            media_type="multipart/form-data",
        )

    if followed:
        assert mode.run(send).status_code == 200
        assert transport.paths() == ["/x", "/y"]
    else:
        with pytest.raises(HTTPStatusError) as caught:
            mode.run(send)
        assert caught.value.status_code == 302
        assert transport.paths() == ["/x"]


def test_a_303_is_followed_after_an_upload_that_reads_once(mode):
    """The GET it becomes carries no body, so nothing is read again."""
    transport = mode.mock(
        Route("POST", "/x", 303, headers={"Location": "/y"}),
        routes=[Route.json("GET", "/y", {})],
    )
    library = mode.library(transport, MAX_REDIRECTS=1)
    assert mode.run(lambda: library.request(
        "POST", "/x", dict, body={"file": ReadOnce()},
        media_type="multipart/form-data",
    )) == {}


def test_a_head_follows_a_307(mode):
    transport = mode.mock(
        Route("HEAD", "/books/1", 307, headers={"Location": "/x"}),
        routes=[Route("HEAD", "/x")],
    )
    library = mode.library(transport, MAX_REDIRECTS=1)
    mode.run(lambda: library.request("HEAD", "/books/1", Response))
    assert transport.paths() == ["/books/1", "/x"]


class Gate(Resource[dict]):
    PATH = "/gate"

    @operation(HTTPMethod.GET, "/", status=401)
    def probe(self) -> Response: ...


class AsyncGate(AsyncResource[dict]):
    PATH = "/gate"

    @operation(HTTPMethod.GET, "/", status=401)
    def probe(self) -> Response: ...


class Gated(Api):
    @mount()
    def gate(self) -> Gate: ...


class AsyncGated(AsyncApi):
    @mount()
    def gate(self) -> AsyncGate: ...


TWINS[Gated] = AsyncGated


def test_an_accepted_401_renews_nothing(call):
    auth = Rotating()
    reply, transport = call(
        Gated,
        [],
        lambda api: api.gate.probe(),
        routes = [Route("GET", "/gate", 401)],
        auth   = auth,
    )
    assert (reply.status_code, len(transport.calls), auth.token) == (401, 1, "A")


def test_a_redirect_to_another_scheme_is_not_followed():
    transport = MockTransport([moved("file:///etc/passwd")])
    with pytest.raises(HTTPStatusError):
        Following(transport=transport).items.get(1)


# ── Idempotency Keys ─────────────────────────────────────────────────────────

def test_a_generated_key_is_the_same_on_every_attempt():
    transport = MockTransport()
    transport.script(
        TransportError("reset"),
        Route.json("POST", "/items", {"id": 1}),
        Route.json("POST", "/items", {"id": 2}),
    )
    api = Keyed(transport=transport, retry=FAST)
    api.items.add({})
    api.items.add({})
    keys = [sent.headers["Idempotency-Key"] for sent in transport.calls]
    assert keys[0] == keys[1] != keys[2]


def test_a_supplied_key_is_sent_as_given():
    transport = MockTransport([Route.json("POST", "/items", {})])
    options   = RequestOptions(idempotency_key="mine")
    Keyed(transport=transport).items.add({}, options=options)
    assert transport.last.headers["Idempotency-Key"] == "mine"


def test_a_read_generates_no_key():
    transport = MockTransport([OK])
    Keyed(transport=transport).items.get(1)
    assert "Idempotency-Key" not in transport.last.headers


def test_a_key_with_nowhere_to_go_is_refused():
    transport = MockTransport()
    options   = RequestOptions(idempotency_key="mine")
    with pytest.raises(RequestValidationError, match="IDEMPOTENCY_HEADER"):
        Api(transport=transport).items.add({}, options=options)
    assert transport.calls == []


# ── Query Parameters ─────────────────────────────────────────────────────────

class Term(str, Enum):
    GTE = "gte"


class Plain(Enum):
    LTE = "lte"


class Worded(Enum):
    ONE = auto()

    def __str__(self) -> str:
        return "one"


@pytest.mark.parametrize("name, sent", [
    (Term.GTE, "gte"), (Plain.LTE, "lte"), (Worded.ONE, "one"),
])
def test_an_enum_parameter_name_is_sent_as_its_value(call, name, sent):
    def operate(client):
        return client.request("GET", "/items/1", dict, params={name: 5})

    _, transport = call(Api, [OK], operate)
    assert [(str(k), v) for k, v in transport.last.query] == [(sent, "5")]


def test_an_option_parameter_is_written_like_any_query_value(call):
    params  = {"id": [1, 2], "f": True, "none": [], "raw": b"x", Plain.LTE: 5}
    options = RequestOptions(params=params)

    def operate(client):
        return client.request(
            "GET", "/items/1", dict, params={"none": 1}, options=options,
        )

    _, transport = call(Api, [OK], operate)
    assert transport.last.query == (
        ("id", "1"), ("id", "2"), ("f", "true"), ("raw", b"x"), ("lte", "5"),
    )


def test_an_option_replaces_the_default_its_enum_name_stands_for(call):
    options = RequestOptions(params={Plain.LTE: "2"})

    def operate(client):
        return client.request("GET", "/items/1", dict, options=options)

    _, transport = call(Api, [OK], operate, params={"lte": "1"})
    assert transport.last.query == (("lte", "2"),)


# ── Request Headers ──────────────────────────────────────────────────────────

def test_a_call_naming_no_header_merges_them_once(call, monkeypatch):
    seen  = []
    merge = requests.merge_headers

    def spy(base, extra):
        seen.append(extra)
        return merge(base, extra)

    monkeypatch.setattr(requests, "merge_headers", spy)
    _, transport = call(Api, [OK], get_one, headers={"X-Team": "a"})
    assert transport.last.headers["X-Team"] == "a"
    assert len(seen) == 1


def test_a_header_named_later_wins_and_none_leaves_it_out(call):
    options = RequestOptions(headers={"x-team": "c", "X-Gone": None})

    def operate(client):
        return client.request(
            "GET", "/items/1", dict, headers={"X-TEAM": "b"}, options=options,
        )

    _, transport = call(
        Api, [OK], operate, headers={"X-Team": "a", "x-gone": "1"},
    )
    names = list(transport.last.headers)
    assert "x-team" in names and "X-TEAM" not in names and "X-Team" not in names
    assert transport.last.headers["x-team"] == "c"
    assert not {"x-gone", "X-Gone"} & set(names)


# ── The Request Hook ─────────────────────────────────────────────────────────

def test_a_hook_can_refuse_a_request_before_it_is_sent(call):
    class OverBudget(Exception): ...

    def refuse(request):
        raise OverBudget

    with pytest.raises(OverBudget):
        call(Api, [OK], get_one, on_request=refuse)


def test_hooks_see_each_attempt_and_no_credential():
    asked, answered = [], []
    transport = MockTransport()
    transport.script(BUSY, OK)
    Api(
        transport   = transport,
        retry       = FAST,
        auth        = BearerAuth("secret"),
        on_request  = asked.append,
        on_response = answered.append,
    ).items.get(1)
    assert [response.status_code for response in answered] == [503, 200]
    assert len(asked) == 2
    assert all("Authorization" not in request.headers for request in asked)


def test_logs_carry_neither_credentials_nor_queries(caplog):
    caplog.set_level("DEBUG", logger="endpoint")
    transport = MockTransport([Route.json("GET", "/next", {})])
    api       = Api(transport=transport, auth=BearerAuth("secret"))
    api.follow(f"{HOST}/next?signature=secret", dict)
    assert "GET https://api.test/next -> 200" in caplog.text
    assert "secret" not in caplog.text


def test_a_request_repr_hides_what_may_be_secret():
    request = Request(
        "GET", HOST,
        params  = (("api_key", "secret"),),
        headers = {"Authorization": "secret"},
        content = b"secret",
    )
    assert "secret" not in repr(request)
    assert "secret" not in repr(Response(200, request=request))


# ── Revalidation ─────────────────────────────────────────────────────────────

FRESH   = Route.json("GET", "/items/1", {"id": 1}, headers={"ETag": '"v1"'})
CHANGED = Route.json("GET", "/items/1", {"id": 2}, headers={"ETag": '"v2"'})
SAME    = Route("GET", "/items/1", 304)


def test_a_stored_body_is_used_only_after_a_304():
    transport = MockTransport()
    transport.script(FRESH, SAME, CHANGED)
    api = Api(transport=transport, cache=MemoryCache())

    assert api.items.get(1) == {"id": 1}
    assert "If-None-Match" not in transport.last.headers
    assert api.items.get(1) == {"id": 1}
    assert transport.last.headers["If-None-Match"] == '"v1"'
    assert api.items.get(1) == {"id": 2}


def test_an_awaited_cache_is_awaited():
    class Remote:
        def __init__(self):
            self.store = {}

        async def get(self, key):
            return self.store.get(key)

        async def set(self, key, value, ttl=None):
            self.store[key] = value

        async def delete(self, key):
            self.store.pop(key, None)

        async def clear(self):
            self.store.clear()

    transport = AsyncMockTransport()
    transport.script(FRESH, SAME)

    async def go():
        api = AsyncApi(transport=transport, cache=Remote())
        return await api.items.get(1), await api.items.get(1)

    assert asyncio.run(go()) == ({"id": 1}, {"id": 1})
    with pytest.raises(ConfigurationError, match="coroutine function"):
        Api(transport=MockTransport(), cache=Remote())


def test_a_caller_revalidating_itself_sees_the_304():
    transport = MockTransport()
    transport.script(FRESH, SAME)
    api = Api(transport=transport, cache=MemoryCache())
    api.items.get(1)
    options = RequestOptions(headers={"if-none-match": '"mine"'})
    with pytest.raises(HTTPStatusError) as caught:
        api.items.get(1, options=options)
    assert caught.value.status_code == 304
    assert transport.last.headers["if-none-match"] == '"mine"'


def test_a_callers_validator_in_capitals_is_never_replaced():
    transport = MockTransport([FRESH])
    api       = Api(transport=transport, cache=MemoryCache())
    options   = RequestOptions(headers={"If-None-Match": '"mine"'})
    for _ in range(2):
        api.items.get(1, options=options)
    assert transport.last.headers["If-None-Match"] == '"mine"'


def test_representations_are_stored_apart():
    cache     = MemoryCache()
    transport = MockTransport([FRESH])
    api       = Api(transport=transport, cache=cache)
    api.items.get(1)
    options = RequestOptions(headers={"Accept": "text/csv"})
    api.items.get(1, options=options)
    assert "If-None-Match" not in transport.last.headers
    assert len(cache) == 2


def test_an_unreadable_entry_costs_a_request_not_a_failure():
    class Garbage(MemoryCache):
        def get(self, key):
            return b"\x00not json"

    api = Api(transport=MockTransport([FRESH]), cache=Garbage())
    assert api.items.get(1) == {"id": 1}


def test_a_304s_headers_replace_the_stored_ones():
    first = Route.json(
        "GET", "/x", {"id": 1}, headers={"ETag": '"v1"', "X-Left": "9"},
    )
    transport = MockTransport()
    transport.script(first, Route("GET", "/x", 304, b"", {"X-Left": "8"}))
    api = Api(transport=transport, cache=MemoryCache())
    api.request("GET", "/x", dict)
    assert api.request("GET", "/x", Response).headers["x-left"] == "8"


def test_an_unsigned_call_is_keyed_without_credentials():
    elsewhere = Route.json("GET", "/y", {}, headers={"ETag": '"v1"'})
    cache     = MemoryCache()
    signing   = Api(
        transport=MockTransport([elsewhere]), cache=cache,
        auth=BearerAuth("ada"),
    )
    signing.follow("https://b.test/y", dict)
    transport = MockTransport([elsewhere])
    Api(transport=transport, cache=cache).follow("https://b.test/y", dict)
    assert transport.last.headers["If-None-Match"] == '"v1"'


class Rotating:
    """A pool of credentials that moves on when one is refused."""

    token = "A"

    def apply(self, request):
        return request.with_headers({"Authorization": self.token})

    def refresh(self, response):
        self.token = "B"
        return True


class CoveringSignature:
    """Signs every header of the request, the validator included."""

    def apply(self, request):
        covered = ",".join(sorted(request.headers))
        return request.with_headers({"X-Signature": covered})


def numbered(mode, answer):
    """Return a transport whose answers all carry the ETag ``"1"``."""
    def respond(request):
        status, body = answer(request)
        if status == 200 and "If-None-Match" in request.headers:
            status, body = 304, b""
        headers = {"ETag": '"1"', "Content-Type": "application/json"}
        if status == 302:
            headers["Location"] = body.decode()
        return Response(status, headers, body, request)

    return mode.transport(fallback=respond)


@pytest.mark.parametrize("first", ["/v/1", None])
def test_a_redirects_target_is_never_answered_with_another_body(mode, first):
    """The second target, or the first redirect, carries the same ETag."""
    latest = [first]

    def answer(request):
        path = request.url.removeprefix("https://library.test")
        if path == "/latest" and latest[0]:
            return 302, latest[0].encode()
        return 200, b'{"at": "%s"}' % path.encode()

    transport = numbered(mode, answer)
    library   = mode.library(
        transport, {"cache": MemoryCache()}, MAX_REDIRECTS=1,
    )
    def get():
        return library.request("GET", "/latest", dict)
    seen = [mode.run(get)["at"]]
    latest[0] = "/v/2"
    seen += [mode.run(get)["at"], mode.run(get)["at"]]
    assert seen == [first or "/latest", "/v/2", "/v/2"]


class TwoCases:
    """Sets one header under two spellings."""

    def apply(self, request):
        headers = {**request.headers, "Accept": "a/b", "accept": "c/d"}
        return replace(request, headers=headers)


def test_a_header_named_in_two_cases_does_not_stop_caching(mode):
    transport = numbered(mode, lambda request: (200, b'{"id": 1}'))
    library   = mode.library(
        transport, {"cache": MemoryCache(), "auth": TwoCases()},
    )

    def get():
        return library.request("GET", "/x", dict)

    assert [mode.run(get), mode.run(get)] == [{"id": 1}] * 2
    assert "If-None-Match" in transport.last.headers


def test_a_signature_covering_the_validator_reuses_nothing(mode):
    """Each 304 answers a request signed otherwise, so it is asked again."""
    transport = numbered(mode, lambda request: (200, b'{"id": 1}'))
    library   = mode.library(
        transport, {"cache": MemoryCache(), "auth": CoveringSignature()},
    )
    def get():
        return library.request("GET", "/x", dict)
    assert [mode.run(get), mode.run(get), mode.run(get)] == [{"id": 1}] * 3
    assert ["If-None-Match" in call.headers for call in transport.calls] == [
        False, True, False, True, False,
    ]


class Pool:
    """Signs with the next of several credentials."""

    def __init__(self, *tokens):
        self.tokens = iter(tokens)

    def apply(self, request):
        return request.with_headers({"Authorization": next(self.tokens)})


def test_an_auth_with_several_keys_never_stores_one_users_page_as_anothers(mode):
    cache = MemoryCache()

    def page(request):
        return b'{"owner": "%s"}' % request.headers["Authorization"].encode()

    def read(auth, etag):
        def respond(request):
            if request.headers.get("If-None-Match") == etag:
                return Response(304, {"ETag": etag}, b"", request)
            return Response(200, {"ETag": etag}, page(request), request)

        library = mode.library(
            mode.transport(fallback=respond), {"cache": cache, "auth": auth},
        )
        return mode.run(lambda: library.request("GET", "/me", dict))["owner"]

    assert read(Pool("ada", "ada"), '"1"') == "ada"
    # The key is ada's and the request bob's, however often `apply` runs.
    assert read(Pool("ada", "bob", "bob", "ada"), '"2"') == "bob"
    assert read(Pool(*["ada"] * 4), '"2"') == "ada"


def test_a_renewed_calls_answer_is_not_kept_for_the_refused_credential(mode):
    revoked = {"A"}

    def answer(request):
        token = request.headers["Authorization"]
        if token in revoked:
            return 401, b"{}"
        return 200, b'{"owner": "%s"}' % token.encode()

    auth    = Rotating()
    library = mode.library(
        numbered(mode, answer), {"cache": MemoryCache(), "auth": auth},
    )

    def get():
        return library.request("GET", "/me", dict)

    assert mode.run(get) == {"owner": "B"}
    auth.token = "A"
    revoked.clear()
    assert mode.run(get) == {"owner": "A"}


def test_a_304_does_not_relabel_the_stored_body(mode):
    stored = Route.json("GET", "/x", {"a": 1}, headers={
        "ETag": '"1"', "Content-Length": "8", "X-Left": "3",
    })
    relabelled = Route("GET", "/x", 304, headers={
        "Content-Type":     "text/xml",
        "Content-Length":   "0",
        "Content-Encoding": "gzip",
        "X-Left":           "2",
    })
    library = mode.library(
        mode.mock(stored, relabelled), {"cache": MemoryCache()},
    )

    def get():
        return library.request("GET", "/x", Result[dict])

    mode.run(get)
    result = mode.run(get)
    assert result.value == {"a": 1}
    assert result.response.headers == {
        "content-type": "application/json", "content-length": "8",
        "etag":         '"1"',              "x-left":         "2",
    }




# ── Streaming ────────────────────────────────────────────────────────────────

BLOB = Route("GET", "/items/raw", content=b"x" * 3000)


def test_a_stream_arrives_in_chunks_and_closes():
    transport = MockTransport([BLOB])
    with Api(transport=transport).items.raw() as stream:
        assert stream.response.status_code == 200
        assert [len(chunk) for chunk in stream] == [1024, 1024, 952]
    assert transport.streams[0].closed


def test_leaving_a_stream_early_closes_it():
    transport = MockTransport([BLOB])
    with Api(transport=transport).items.raw() as stream:
        next(iter(stream))
    assert transport.streams[0].closed


def test_an_awaited_stream_reads_and_closes():
    transport = AsyncMockTransport([BLOB])

    async def go():
        async with await AsyncApi(transport=transport).items.raw() as stream:
            return [len(chunk) async for chunk in stream]

    assert asyncio.run(go()) == [1024, 1024, 952]
    assert transport.streams[0].closed


def test_a_break_leaves_an_awaited_stream_open_until_the_block_ends():
    async def go():
        transport = AsyncMockTransport([BLOB])
        async with await AsyncApi(transport=transport).items.raw() as stream:
            async for _ in stream:
                break
            await asyncio.sleep(0.01)
            assert not stream.closed
            assert (await stream.read()).content == BLOB.content[1024:]
        with pytest.raises(KeyError):
            async with await AsyncApi(transport=transport).items.raw() as other:
                async for _ in other:
                    raise KeyError
        assert stream.closed and other.closed

    asyncio.run(go())


def test_a_break_leaves_a_stream_open_until_the_block_ends():
    transport = MockTransport([BLOB])
    with Api(transport=transport).items.raw() as stream:
        for _ in stream:
            break
        assert not stream.closed
        assert stream.read().content == BLOB.content[1024:]

    # A generator of chunks, as a real transport gives, not the mock list.
    released = []
    with pytest.raises(KeyError):
        chunks = (c for c in [b"a", b"b"])
        with Stream(Response(200), chunks, lambda: released.append(1)) as other:
            next(iter(other))
            assert other.read().content == b"b"
            raise KeyError
    with Stream(Response(200), (c for c in [b"a", b"b"]), lambda: None) as kept:
        next(iter(kept))
        assert not kept.closed
        assert kept.read().content == b"b"
    assert released == [1] and stream.closed and kept.closed


def test_a_read_that_failed_fails_again():
    def lost():
        yield b"a"
        raise TransportError("lost")

    def interrupted():
        yield b"a"
        raise KeyboardInterrupt

    stream = Stream(Response(200), lost(), lambda: None)
    for _ in range(2):
        with pytest.raises(TransportError, match="lost"):
            stream.read()
    stream = Stream(Response(200), interrupted(), lambda: None)
    with pytest.raises(KeyboardInterrupt):
        stream.read()
    with pytest.raises(TransportError, match="interrupted"):
        stream.read()


def test_an_awaited_read_that_failed_fails_again():
    async def lost():
        yield b"a"
        raise TransportError("lost")

    async def slow():
        yield b"a"
        await asyncio.sleep(10)

    async def closer():
        pass

    async def go():
        stream = AsyncStream(Response(200), lost(), closer)
        for _ in range(2):
            with pytest.raises(TransportError, match="lost"):
                await stream.read()
        stream = AsyncStream(Response(200), slow(), closer)
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(stream.read(), 0.01)
        assert stream.closed
        with pytest.raises(TransportError, match="interrupted"):
            await stream.read()

    asyncio.run(go())


def counted_stream(mode, release, chunks=(), head=Response(200)):
    """Return `mode`'s stream over `chunks`, calling `release` to close."""
    if mode is BLOCKING:
        return Stream(head, iter(chunks), release)

    async def later():
        for chunk in chunks:
            yield chunk

    async def closer():
        release()

    return AsyncStream(head, later(), closer)


class Stopped(BaseException):
    """Stands for an interrupt, which is not an `Exception`."""


@pytest.mark.parametrize("failure", [TransportError("lost"), Stopped()])
def test_a_loop_that_fails_closes_the_stream(mode, failure):
    def chunks():
        yield b"a"
        raise failure

    released = []
    stream   = counted_stream(mode, lambda: released.append(1), chunks())

    async def go():
        async for _ in stream:
            pass

    with pytest.raises(type(failure)):
        if mode is BLOCKING:
            list(stream)
        else:
            asyncio.run(go())
    assert released == [1]


def test_read_keeps_the_status_and_headers(mode):
    head = Response(
        201,
        {"etag": "v1"},
        request   = Request("GET", f"{HOST}/items/raw"),
        raw       = object(),
        elapsed   = 0.5,
        cacheable = False,
    )
    stream = counted_stream(mode, lambda: None, [b"a", b"b"], head)
    whole  = mode.run(stream.read)
    assert (whole.status_code, whole.etag, whole.content) == (201, "v1", b"ab")
    assert (whole.request, whole.raw) == (head.request, head.raw)
    assert (whole.elapsed, whole.cacheable) == (0.5, False)


def test_closing_twice_releases_once(mode):
    released = []
    stream   = counted_stream(mode, lambda: released.append(1))
    mode.run(stream.close)
    mode.run(stream.close)
    assert released == [1]


def test_two_tasks_closing_at_once_release_once():
    async def go():
        released = []

        async def closer():
            # Lets the second task in while the first is still releasing.
            await asyncio.sleep(0)
            released.append(1)

        async def chunks():
            yield b""

        stream = AsyncStream(Response(200), chunks(), closer)
        await asyncio.gather(stream.close(), stream.close())
        assert released == [1]

    asyncio.run(go())


def test_a_closer_that_fails_is_not_run_again(mode):
    calls = []

    def release():
        calls.append(1)
        raise OSError("release failed")

    stream = counted_stream(mode, release)
    with pytest.raises(OSError, match="release failed"):
        mode.run(stream.close)
    mode.run(stream.close)
    assert calls == [1]


def test_a_routes_own_content_type_wins():
    route = Route.json(
        "GET", "/x", {}, headers={"content-type": "application/problem+json"},
    )
    assert route.headers["content-type"] == "application/problem+json"


def test_a_closed_mock_stream_cannot_be_read():
    transport = MockTransport([BLOB, Route("GET", "/items/none", content=b"")])
    for path, chunks in [("raw", 0), ("raw", 1), ("none", 0)]:
        request = Request("GET", f"https://h.test/items/{path}")
        opened  = transport.stream(request)
        for _ in zip(range(chunks), opened):
            pass
        opened.close()
        with pytest.raises(TransportError, match="closed"):
            opened.read()


def test_a_closed_awaited_mock_stream_cannot_be_read():
    async def go():
        transport = AsyncMockTransport([BLOB])
        request   = Request("GET", "https://h.test/items/raw")
        for chunks in (0, 1):
            opened = await transport.stream(request)
            if chunks:
                async for _ in opened:
                    break
            await opened.close()
            with pytest.raises(TransportError, match="closed"):
                await opened.read()

    asyncio.run(go())


def test_a_mock_streams_head_has_no_body(mode):
    transport = mode.transport([Route("GET", "/x", content=b"abc")])
    stream    = mode.run(
        lambda: transport.stream(Request("GET", "https://h.test/x")),
    )
    assert stream.response.content == b""


def test_a_rejected_stream_raises_with_its_body():
    transport = MockTransport([
        Route.json("GET", "/items/raw", {"why": "gone"}, 404),
    ])
    with pytest.raises(NotFoundError) as caught:
        Api(transport=transport).items.raw()
    assert caught.value.body == {"why": "gone"}
    assert transport.streams[0].closed


def test_a_retried_stream_closes_the_failed_attempt():
    transport = MockTransport([BLOB])
    transport.script(Route("GET", "/items/raw", 503))
    stream = Api(transport=transport, retry=FAST).items.raw()
    assert transport.streams[0].closed and not stream.closed
    assert stream.read().content == BLOB.content


class WrongMode(Resource[dict]):
    @operation(HTTPMethod.GET, "/")
    def go(self) -> AsyncStream: ...


class Bad(Client):
    HOST = HOST

    @mount()
    def wrong(self) -> WrongMode: ...


def test_a_stream_of_the_other_mode_is_rejected():
    with pytest.raises(DefinitionError, match="other execution mode"):
        Bad(transport=MockTransport()).wrong.go()


def test_a_transport_without_streaming_says_so():
    class Plain:
        def send(self, request): ...
        def close(self): ...

    with pytest.raises(ConfigurationError, match="no stream"):
        Api(transport=Plain()).items.raw()


# ── Response Contracts ───────────────────────────────────────────────────────

def test_a_result_carries_the_value_and_the_headers():
    link  = '</items/2>; rel="next last", <https://b.test/x,y>; rel=prev'
    route = Route.json("GET", "/items/1", {"id": 1}, headers={"Link": link})
    found = Api(transport=MockTransport([route])).items.full(1)
    assert found.value == {"id": 1}
    assert found.response.links == {
        "next": "https://api.test/items/2",
        "last": "https://api.test/items/2",
        "prev": "https://b.test/x,y",
    }


def test_a_declared_media_type_is_asked_for_and_enforced():
    archive   = Route("GET", "/items/zip", content=b"PK", headers={
        "content-type": "application/zip",
    })
    transport = MockTransport([archive])
    api       = Api(transport=transport)
    assert api.items.archive() == b"PK"
    assert transport.last.headers["Accept"] == "application/zip"

    transport.add(Route.json("GET", "/items/zip", {"oops": True}))
    with pytest.raises(ResponseDecodingError, match="application/json"):
        api.items.archive()


def labelled(media):
    headers = {} if media is None else {"content-type": media}
    return Route("GET", "/items/zip", content=b"PK", headers=headers)


def test_a_mislabelled_stream_is_closed_and_refused():
    blocking = MockTransport([labelled("text/html")])
    with pytest.raises(ResponseDecodingError, match="text/html"):
        Api(transport=blocking).items.export()
    assert blocking.streams[0].closed

    awaited = AsyncMockTransport([labelled("text/html")])
    with pytest.raises(ResponseDecodingError, match="text/html"):
        asyncio.run(AsyncApi(transport=awaited).items.export())
    assert awaited.streams[0].closed


@pytest.mark.parametrize("media", [
    "application/zip; v=1", "application/octet-stream", None,
])
def test_a_stream_of_the_declared_type_is_returned_open(call, media):
    stream, transport = call(
        Api, [], lambda client: client.items.export(), [labelled(media)],
    )
    assert not stream.closed and not transport.streams[0].closed


@pytest.mark.parametrize("arguments, prefer", [
    ({},                                                         "wait"),
    ({"prefer": "argument"},                                     "argument"),
    ({"options": RequestOptions(headers={"PREFER": "options"})}, "options"),
])
def test_an_operation_sends_its_own_headers(call, arguments, prefer):
    _, transport = call(
        Api,
        [],
        lambda client: client.items.beta(**arguments),
        [Route.json("GET", "/items/beta", {})],
        headers = {"Prefer": "client", "Accept": "text/plain"},
    )
    sent = {k.lower(): v for k, v in transport.last.headers.items()}
    assert sent["prefer"] == prefer
    assert sent["accept"] == "application/vnd.x+json"
    assert len(sent) == len(transport.last.headers)


# ── Error Messages ───────────────────────────────────────────────────────────

class Explained(Api):
    @staticmethod
    def error_message(body):
        return body["error"]["message"]


class AsyncExplained(AsyncApi):
    error_message = staticmethod(Explained.error_message)


TWINS[Explained] = AsyncExplained

WHY       = b'{"error": {"message": "why"}}'
WHY_XML   = b"<r><error><message>why</message></error></r>"
NOT_FOUND = f"GET {HOST}/items/1 returned 404"


def rejection(content, media="application/json"):
    return Route("GET", "/items/1", 404, content, {"content-type": media})


@pytest.mark.parametrize("operate", [
    get_one, lambda client: client.request("GET", "/items/1", dict),
])
@pytest.mark.parametrize("content, media", [
    (WHY,     "application/json"),
    (WHY,     "text/xml"),
    (WHY,     "text/csv"),
    (WHY_XML, "text/xml"),
])
def test_an_error_carries_the_apis_own_message(call, operate, content, media):
    with pytest.raises(NotFoundError) as caught:
        call(Explained, [rejection(content, media)], operate)
    assert caught.value.body   == {"error": {"message": "why"}}
    assert caught.value.detail == "why"
    assert str(caught.value)   == f"{NOT_FOUND}: why"


@pytest.mark.parametrize("content, media", [
    (b"",                              "application/json"),
    (b"<broken",                       "text/xml"),
    (b"plain",                         "text/plain"),
    (b"[]",                            "application/json"),
    (b'{"error": {"message": 3}}',     "application/json"),
    (b'{"error": {"message": ""}}',    "application/json"),
    (b'{"error": {"message": null}}',  "application/json"),
])
def test_an_unreadable_message_never_hides_the_failure(content, media):
    transport = MockTransport([rejection(content, media)])
    with pytest.raises(NotFoundError) as caught:
        get_one(Explained(transport=transport))
    assert caught.value.detail is None
    assert str(caught.value) == NOT_FOUND


def test_an_error_rule_reads_a_body_the_client_can_decode(call):
    """The retry policy asks the rule too, and must get the same answer."""
    def classify(response):
        body = response.error_body
        busy = body is not None and body["error"]["message"] == "why"
        return RateLimitError if busy else None

    class Ruled(Explained):
        ERRORS = {404: classify}

    class AsyncRuled(AsyncExplained):
        ERRORS = {404: classify}

    TWINS[Ruled] = AsyncRuled
    for content, media in ((WHY, "application/json"), (WHY_XML, "text/xml")):
        with pytest.raises(RateLimitError) as caught:
            call(Ruled, [rejection(content, media)], get_one)
        assert caught.value.body == caught.value.response.error_body

        transport = MockTransport([Route.json("GET", "/items/1", {"id": 1})])
        transport.script(rejection(content, media))
        policy = RetryPolicy(base_delay=0.0)
        get_one(Ruled(transport=transport, retry=policy))
        assert len(transport.calls) == 2

    with pytest.raises(NotFoundError):
        call(Ruled, [rejection(b"<broken", "text/xml")], get_one)


def test_a_client_does_not_show_its_hosts_password():
    api = Api(host="https://user:pw@h.test", transport=MockTransport([]))
    assert "h.test" in repr(api) and "pw" not in repr(api)


def test_a_broken_hook_is_logged_by_type_alone(caplog):
    class Broken(Api):
        @staticmethod
        def error_message(body):
            raise ValueError(body["error"]["message"])

    caplog.set_level("DEBUG", logger="endpoint")
    transport = MockTransport([rejection(WHY)])
    with pytest.raises(NotFoundError) as caught:
        get_one(Broken(transport=transport))
    assert str(caught.value) == NOT_FOUND
    assert "ValueError" in caplog.text and "why" not in caplog.text


def test_an_exception_may_define_its_own_detail_and_constructor():
    class Own(NotFoundError):
        def __init__(self, message, response):
            super().__init__(message, response)
            self.seen = True

        @property
        def detail(self):
            return f"own: {self}"

    class Mapped(Explained):
        ERRORS = {404: Own}

    transport = MockTransport([rejection(WHY)])
    with pytest.raises(Own) as caught:
        get_one(Mapped(transport=transport))
    assert caught.value.seen
    assert caught.value.detail == f"own: {NOT_FOUND}: why"


@pytest.mark.parametrize("duplicate", [
    copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value)),
], ids=["copy", "deepcopy", "pickle"])
def test_a_rejected_response_can_be_duplicated(mode, duplicate):
    route   = Route("GET", "/x", 404, WHY_XML, {"Content-Type": "text/xml"})
    library = mode.library(mode.mock(route), {"auth": BearerAuth("t")})
    with pytest.raises(NotFoundError) as caught:
        mode.run(lambda: library.request("GET", "/x", dict))
    error = caught.value
    body  = {"error": {"message": "why"}}
    assert duplicate(error.response).error_body == body
    assert duplicate(error).response.status_code == 404
    assert b"BearerAuth" not in pickle.dumps(error.response)


@pytest.mark.parametrize("media, content, body", [
    ("text/csv", b"", None),
    ("text/csv; charset=latin-1", "a\n\xe9\n".encode("latin-1"), [{"a": "\xe9"}]),
])
def test_an_error_body_read_by_a_codec(mode, media, content, body):
    route   = Route("GET", "/x", 404, content, {"Content-Type": media})
    library = mode.library(mode.mock(route))
    with pytest.raises(NotFoundError) as caught:
        mode.run(lambda: library.request("GET", "/x", dict))
    assert caught.value.body == body


def test_an_empty_error_body_is_not_explained(mode):
    seen    = []
    library = mode.library(
        mode.mock(Route("GET", "/x", 404)),
        error_message=staticmethod(seen.append),
    )
    with pytest.raises(NotFoundError) as caught:
        mode.run(lambda: library.request("GET", "/x", dict))
    assert str(caught.value) and seen == []


# ── Imperative Requests ──────────────────────────────────────────────────────

def test_a_client_sends_what_no_operation_declares(call):
    result, transport = call(
        Api, [],
        lambda api: api.request(
            "PATCH", "/things/{name}", dict,
            path_params = {"name": "a/b"},
            params      = {"dry": True, "skip": None},
            body        = {"x": 1},
        ),
        routes = [Route.json("PATCH", "/things/a%2Fb", {"ok": True})],
        auth   = BearerAuth("secret"),
    )
    assert result == {"ok": True}
    assert transport.last.query     == (("dry", "true"),)
    assert transport.last.json()    == {"x": 1}
    assert transport.last.headers["Authorization"] == "Bearer secret"


def test_a_component_sends_beneath_its_own_path(call):
    _, transport = call(
        Api, [],
        lambda api: api.items.request(
            "GET", "/{item_id}/tags", list, {"item_id": 4},
        ),
        routes = [Route.json("GET", "/items/4/tags", [])],
    )
    assert transport.last.path == "/items/4/tags"


def test_a_presigned_url_is_sent_untouched_and_unsigned():
    signed    = "https://bucket.test/key?sig=a%2Fb&expires=1"
    transport = MockTransport([Route("PUT", "/key", 200)])
    api       = Api(
        transport = transport,
        auth      = BearerAuth("secret"),
        params    = {"format": "json"},
    )
    api.request("PUT", signed, None, body=b"data", media_type="image/png")
    assert transport.last.url     == signed
    assert transport.last.content == b"data"
    assert transport.last.headers == {"Content-Type": "image/png"}


def test_a_text_body_under_json_is_a_json_string():
    transport = MockTransport([Route.json("POST", "/x", {})])
    Client(HOST, transport=transport).request("POST", "/x", dict, body="a")
    assert transport.last.content == b'"a"'


def test_a_codec_is_given_plain_values():
    @dataclass
    class Item:
        a: int

    transport = MockTransport([Route.json("POST", "/x", {})])
    Client(HOST, transport=transport).request(
        "POST", "/x", dict,
        body=Item(1), media_type="application/x-www-form-urlencoded",
    )
    assert transport.last.content == b"a=1"


def test_only_form_data_is_sent_in_parts():
    transport = MockTransport([Route.json("POST", "/x", {})])
    with pytest.raises(RequestEncodingError):
        Client(HOST, transport=transport).request(
            "POST", "/x", dict, body={"a": "1"}, media_type="multipart/mixed",
        )
    assert transport.calls == []


@pytest.mark.parametrize("kind", [bytearray, memoryview])
def test_a_buffer_is_sent_as_bytes_alone_or_in_a_tuple(kind):
    transport = MockTransport([Route.json("POST", "/x", {})])
    Client(HOST, transport=transport).request(
        "POST", "/x", dict,
        body       = {"a": kind(b"x"), "b": ("n", kind(b"y"), "text/plain")},
        media_type = "multipart/form-data",
    )
    (_, bare), (_, (_, held, _)) = transport.last.files
    assert type(bare) is bytes and type(held) is bytes


def test_a_file_tuple_takes_text_and_no_more_than_four_items():
    transport = MockTransport([Route.json("POST", "/x", {})])
    api       = Client(HOST, transport=transport)

    def send(part):
        api.request(
            "POST", "/x", dict,
            body={"f": part}, media_type="multipart/form-data",
        )

    send(("n", "text"))
    with pytest.raises(RequestEncodingError):
        send(("n", b"x", "text/plain", {}, "extra"))


def test_a_relative_link_stays_under_the_hosts_path():
    transport = MockTransport([Route.json("GET", "/api/x", {})])
    Client(f"{HOST}/api", transport=transport).follow("x", dict)
    assert transport.last.path == "/api/x"


def test_a_bad_link_is_reported_without_its_password():
    api = Client(HOST, transport=MockTransport())
    with pytest.raises(RequestValidationError) as caught:
        api.follow("//user:hunter2@[", dict)
    assert "hunter2" not in str(caught.value)


type OptionalBody = bytes


# Optional[bytes] is its own case: before 3.14 it is not a `UnionType`.
@pytest.mark.parametrize("model", [OptionalBody | None, Optional[bytes]])
def test_an_optional_body_type_is_opened(model):
    transport = MockTransport([Route("GET", "/x", content=b"abc")])
    api       = Client(HOST, transport=transport)
    assert api.request("GET", "/x", model) == b"abc"


def test_the_adapter_sees_the_whole_declared_type():
    transport = MockTransport([Route("GET", "/x", content=b"null")])
    api       = Client(HOST, transport=transport)
    assert api.request("GET", "/x", dict | None) is None


# ── Accepted Decisions ───────────────────────────────────────────────────────

@pytest.mark.parametrize("ada, bob", [
    ({"auth": BearerAuth("ada")}, {"auth": BearerAuth("bob")}),
    (
        {"auth": ApiKeyAuth("ada", "key", "query")},
        {"auth": ApiKeyAuth("bob", "key", "query")},
    ),
    ({"headers": {"X-User": "ada"}}, {"headers": {"X-User": "bob"}}),
])
def test_two_users_sharing_a_store_never_see_each_other(ada, bob):
    """Both hold ``"1"``, as an API numbering its ETags per user allows."""
    store = MemoryCache()
    seen  = []
    for settings, name in ((ada, "ada"), (bob, "bob"), (ada, "ada")):
        def answer(request, name=name):
            validated = "If-None-Match" in request.headers
            return Response(
                304 if validated else 200,
                {"ETag": '"1"', "Content-Type": "application/json"},
                b"" if validated else b'{"user": "%s"}' % name.encode(),
                request,
            )

        transport = MockTransport(fallback=answer)
        api       = Client(HOST, transport=transport, cache=store, **settings)
        seen.append((api.request("GET", "/me", dict)["user"],
                     "If-None-Match" in transport.last.headers))
    assert seen == [("ada", False), ("bob", False), ("ada", True)]


def test_a_response_header_is_found_in_any_case():
    reply = Response(200, {"ETag": '"1"', "X-Left": "3"})
    assert reply.headers["etag"] == reply.headers["ETAG"] == '"1"'
    assert reply.headers.get("x-LEFT") == "3"
    assert "Etag" in reply.headers
    assert "missing" not in reply.headers
    assert reply.headers == {"etag": '"1"', "x-left": "3"}
    assert reply.etag == '"1"'


@pytest.mark.parametrize("body, media, sent", [
    ({"a": 1},     "application/x-www-form-urlencoded", "application/x-www-form"),
    ({"a": 1},     "application/merge-patch+json",      "application/merge-patch"),
    (b"x",         "image/png",                         "image/png"),
    ({"f": b"x"},  "multipart/form-data",               "multipart/form-data; b"),
    ({"a": 1},     "application/json",                  "application/vnd.api+json"),
])
def test_a_bodys_own_type_wins_over_a_client_header(body, media, sent):
    seen = []

    def answer(request):
        seen.append(request.headers["content-type"])
        return httpx2.Response(200, json={})

    session = httpx2.Client(transport=httpx2.MockTransport(answer))
    client  = Client(
        host      = "https://a.test",
        headers   = {"content-type": "application/vnd.api+json"},
        transport = HTTPXTransport(session),
    )
    client.request("POST", "/x", dict, body=body, media_type=media)
    assert seen[0].startswith(sent)


def test_a_query_key_replaces_a_parameter_of_its_name():
    transport = MockTransport([Route("GET", "/x", 200, {})])
    client    = Client(
        host      = "https://a.test",
        params    = {"key": "other", "page": "1"},
        transport = transport,
        auth      = ApiKeyAuth("K", "key", "query"),
    )
    client.request("GET", "/x", dict, params={"key": "mine"})
    assert transport.last.query == (("page", "1"), ("key", "K"))


@pytest.mark.parametrize("query, added", [
    ("monkey=1", True), ("KEY=1", True), ("key=", False), ("k%65y=1", False),
])
def test_only_the_named_query_parameter_keeps_the_key_off(query, added):
    request = Request("GET", f"https://a.test/?{query}")
    applied = ApiKeyAuth("K", "key", "query").apply(request)
    assert (("key", "K") in applied.params) is added


@pytest.mark.parametrize("limits", [
    {"timeout": -1}, {"timeout": 0}, {"timeout": False},
    {"timeout": float("nan")}, {"timeout": -float("inf")}, {"timeout": "5"},
    {"timeout": Decimal("NaN")}, {"timeout": (1.0, 2.0)},
    {"deadline": float("nan")}, {"deadline": "5"}, {"deadline": b"5"},
])
def test_a_per_call_limit_that_is_no_number_of_seconds_is_refused(limits):
    with pytest.raises(RequestValidationError, match="of seconds"):
        RequestOptions(**limits)


class FloatOnlySeconds:
    """Stands for another library's scalar, which only converts."""

    def __float__(self) -> float:
        return 5.0


@pytest.mark.parametrize("given", [
    5, 5.0, True, float("inf"), Fraction(5), Decimal(5), FloatOnlySeconds(),
])
def test_a_per_call_limit_of_any_number_type_is_held_as_one(given):
    options = RequestOptions(timeout=given, deadline=given)
    assert isinstance(options.timeout, (int, float))
    assert isinstance(options.deadline, (int, float))


def test_a_spent_deadline_and_no_limit_are_accepted():
    for spent in (0, -1, -float("inf")):
        assert RequestOptions(deadline=spent).deadline == spent
    assert RequestOptions(timeout=None, deadline=None).timeout is None
