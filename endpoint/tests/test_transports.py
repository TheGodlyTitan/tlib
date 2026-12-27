"""Covers both HTTPX transports over a loopback socket.

A timeout has to be real to be tested at this level, so those tests wait a
twentieth of a second. Every other wait is for an event, polled where the
server sets none.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar, DefaultCookiePolicy
from threading import Thread
import functools
import asyncio
import socket
import traceback
import logging
import json
import time

import httpx2
import pytest

from endpoint import (
    RequestValidationError,
    ConfigurationError,
    ResponseDecodingError,
    EndpointTimeoutError,
    DeadlineExceededError,
    AsyncHTTPXTransport,
    HTTPStatusError,
    RequestOptions,
    HTTPXTransport,
    TransportError,
    RetryPolicy,
    MemoryCache,
    ApiKeyAuth,
    BearerAuth,
    BasicAuth,
    Response,
    Request,
)
from endpoint.transports.httpx_messages import read_elapsed
from endpoint.transports.log_filter import FILTER

from library import AWAITED, BLOCKING
from loopback import LoopbackServer


@pytest.fixture(scope="module")
def server():
    with LoopbackServer() as first, LoopbackServer() as second:
        first.other = second.url
        yield first


@pytest.fixture
def send(mode, server):
    """Return a runner sending one undeclared request in either mode."""
    def run(method, path, response=dict, settings=None, attributes=None, **options):
        kind    = type("Wire", (mode.client,), attributes or {})
        library = {"host": server.url, "timeout": 5.0, **(settings or {})}
        if mode is BLOCKING:
            with kind(**library) as api:
                return api.request(method, path, response, **options)

        async def go():
            async with kind(**library) as api:
                return await api.request(method, path, response, **options)
        return asyncio.run(go())
    return run


# ── What is sent ─────────────────────────────────────────────────────────────

def test_text_survives_the_wire_unchanged(send):
    text = "a&b=c d+é/%20?#"
    echo = send("GET", "/get", params={"text": text, "tag": ["x", "y z"]})
    assert echo["args"] == {"text": text, "tag": ["x", "y z"]}


def test_a_query_joins_one_already_in_the_url(send, server):
    url  = f"{server.url}/get?a=1#part"
    echo = send("GET", url, params={"b": "2"})
    assert echo["args"] == {"a": "1", "b": "2"}


@pytest.mark.parametrize("lent", [True, False])
def test_a_client_with_params_keeps_the_query(mode, server, lent):
    options = {"params": {"a": "lost", "v": "2"}, "base_url": server.url}
    calls   = [
        Request("GET", url, params=(("b", "3"),))
        for url in (f"{server.url}/get?a=1", "/get?a=1")
    ]

    def blocking():
        with httpx2.Client(**options) as session:
            wire = HTTPXTransport(session) if lent else HTTPXTransport(**options)
            for request in calls:
                yield wire.send(request)
                yield wire.stream(request).read()
            wire.close()

    async def awaited():
        async with httpx2.AsyncClient(**options) as session:
            wire = (
                AsyncHTTPXTransport(session) if lent
                else AsyncHTTPXTransport(**options)
            )
            found = []
            for request in calls:
                found.append(await wire.send(request))
                found.append(await (await wire.stream(request)).read())
            await wire.close()
            return found

    found = list(blocking()) if mode is BLOCKING else asyncio.run(awaited())
    for response in found:
        assert json.loads(response.content)["args"] == {
            "a": "1", "b": "3", "v": "2",
        }


@pytest.mark.parametrize("body, media, field, expected", [
    ({"a": [1, None]}, "application/json", "json", {"a": [1, None]}),
    ({"a": {"b": "é & c"}}, "application/x-www-form-urlencoded", "form",
     {"a[b]": "é & c"}),
    ({"file": ("a.txt", b"contents", "text/plain")}, "multipart/form-data",
     "files", {"file": "contents"}),
    ("plain", "text/plain", "data", "plain"),
    (b"bytes", "application/octet-stream", "data", "bytes"),
])
def test_each_body_form_arrives(send, body, media, field, expected):
    echo = send("POST", "/post", body=body, media_type=media)
    assert echo[field] == expected
    assert echo["headers"]["Content-Type"].startswith(media)


@pytest.mark.parametrize("auth, path", [
    (BasicAuth("u", "p"), "/basic-auth/u/p"), (BearerAuth("t"), "/bearer"),
])
def test_credentials_are_accepted_by_a_server_that_checks(send, auth, path):
    assert send("GET", path, settings={"auth": auth})["authenticated"]


# ── What comes back ──────────────────────────────────────────────────────────

def test_a_response_is_read_whole(send):
    response = send("GET", "/gzip", Response)
    assert response.json() == {"gzipped": True}
    assert response.elapsed > 0
    assert isinstance(response.raw, httpx2.Response)
    assert response.request.method == "GET"


def test_a_head_and_an_empty_answer_have_no_body(send):
    assert send("HEAD", "/get", Response).content == b""
    assert send("GET", "/status/204") is None


def test_a_body_that_is_not_what_it_says_is_a_decoding_error(send):
    with pytest.raises(ResponseDecodingError):
        send("GET", "/malformed")


# ── Failures ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", [
    "/truncated", "/dropped", "/garbage", "/cut-chunk", "http://127.0.0.1:9/",
])
@pytest.mark.parametrize("streamed", [False, True], ids=["whole", "stream"])
def test_a_broken_exchange_is_a_transport_error(mode, server, path, streamed):
    async def go():
        async with AWAITED.client(host=server.url, timeout=5.0) as library:
            if not streamed:
                return await library.request("GET", path, bytes)
            return await (await library.request("GET", path, mode.stream)).read()

    with pytest.raises(TransportError) as caught:
        if mode is AWAITED:
            asyncio.run(go())
        with BLOCKING.client(host=server.url, timeout=5.0) as library:
            if streamed:
                library.request("GET", path, mode.stream).read()
            library.request("GET", path, bytes)
    # These two are quoted by h11, so its own error is left out.
    if path in ("/garbage", "/cut-chunk"):
        assert caught.value.__cause__ is None
    else:
        assert isinstance(caught.value.__cause__, httpx2.HTTPError)


OK      = b"HTTP/1.1 200 OK\r\n"
CHUNKED = OK + b"Transfer-Encoding: chunked\r\n\r\n"


@pytest.mark.parametrize("answer, kind", [
    (OK + b"Set-Cookie: sid=SECRET\0\r\n\r\n",             "header line"),
    (OK + b"X-Token : SECRET\r\n\r\n",                    "header line"),
    (b"Set-Cookie: sid=SECRET\r\n\r\n",                   "status line"),
    (CHUNKED + b"2\r\n{}\r\n0\r\nX-Token : SECRET\r\n\r\n", "header line"),
    (CHUNKED + b'{"access_token": "SECRET"}\r\n\r\n',      "chunk header"),
], ids=["value", "name", "status", "trailer", "chunk"])
@pytest.mark.parametrize("streamed", [False, True], ids=["whole", "stream"])
def test_a_malformed_answer_is_not_quoted(mode, answer, kind, streamed):
    def talk():
        peer, _ = listener.accept()
        with peer:
            peer.recv(65536)
            peer.sendall(answer)

    def ask(library):
        if streamed:
            return mode.read(lambda: library.request("GET", "/x", mode.stream))
        return mode.run(lambda: library.request("GET", "/x", bytes))

    with socket.create_server(("127.0.0.1", 0)) as listener:
        thread = Thread(target=talk, daemon=True)
        thread.start()
        port    = listener.getsockname()[1]
        library = mode.client(host=f"http://127.0.0.1:{port}", timeout=5.0)
        with pytest.raises(TransportError, match=f"an illegal {kind}$") as caught:
            ask(library)
        thread.join()
    # The traceback quotes lines of this test, none of which hold the answer.
    assert "SECRET" not in "".join(traceback.format_exception(caught.value))
    assert caught.value.__cause__ is None


def test_a_redirect_to_a_malformed_url_does_not_show_it(mode):
    """httpx2 2.0 quotes part of the ``Location``, a password included."""
    def answer(request):
        raise httpx2.RemoteProtocolError(
            "Invalid URL in location header: Invalid port: 'SECRET'.",
        )

    kind      = HTTPXTransport if mode is BLOCKING else AsyncHTTPXTransport
    transport = kind(transport=httpx2.MockTransport(answer))
    with pytest.raises(TransportError, match="location header$") as caught:
        mode.run(lambda: transport.send(Request("GET", "https://library.test/")))
    assert caught.value.__cause__ is None


def wire_of(mode, answer, **options):
    """Return a transport of `mode` whose server is `answer`."""
    kind = HTTPXTransport if mode is BLOCKING else AsyncHTTPXTransport
    return kind(transport=httpx2.MockTransport(answer), **options)


class H2Error(Exception):
    """Stands in for h2's own, which is known by its module."""


H2Error.__module__ = "h2.exceptions"


class BrokenStream(httpx2.SyncByteStream, httpx2.AsyncByteStream):
    """A body h2 refuses while it is read."""

    def __iter__(self):
        raise H2Error("Expected 9 bytes, received 3")
        yield

    async def __aiter__(self):
        raise H2Error("Expected 9 bytes, received 3")
        yield


def receive_data(text):
    """Refuse an answer from a function of the name h2's own has."""
    raise H2Error(text)


def send_headers(text):
    """Refuse a request from a function of the name h2's own has."""
    raise H2Error(text)


def h2_refusal(refuse, text):
    """Return a handler raising as HTTPX does where h2 refuses something."""
    def answer(request):
        try:
            try:
                refuse(text)
            except H2Error as error:
                raise ValueError(error)
        except ValueError as wrapped:
            raise httpx2.LocalProtocolError(text) from wrapped

    return answer


def bad_status(request, status="SECRET"):
    """Raise as httpcore2 does, from a function of its name in its module."""
    scope = {"__name__": "httpcore2._sync.http2"}
    exec("def _receive_response(status): return int(status)", scope)
    scope["_receive_response"](status)


@pytest.mark.parametrize("answer", [
    bad_status,
    lambda request: httpx2.Response(200, stream=BrokenStream()),
    h2_refusal(receive_data, "Invalid content-length header: b'x9'"),
    h2_refusal(receive_data, "Error decoding header block: x"),
    h2_refusal(receive_data, "cannot receive data before headers"),
    h2_refusal(receive_data, "Oversized header block: x"),
    h2_refusal(receive_data, "Trailers must have END_STREAM set"),
], ids=[
    "status", "body", "length", "header block", "early", "oversized", "trailers",
])
@pytest.mark.parametrize("streamed", [False, True], ids=["whole", "stream"])
def test_an_answer_h2_refuses_is_a_transport_error(mode, answer, streamed):
    library = mode.library(wire_of(mode, answer))

    def ask():
        if streamed:
            return mode.read(lambda: library.request("GET", "/x", mode.stream))
        return mode.run(lambda: library.request("GET", "/x", bytes))

    with pytest.raises(TransportError, match="not valid HTTP/2") as caught:
        ask()
    assert "SECRET" not in "".join(traceback.format_exception(caught.value))


@pytest.mark.parametrize("value", [
    "gzip", "content-length", "decoding header block",
])
def test_a_request_header_h2_refuses_is_the_requests_fault(mode, value):
    text = f"Invalid value for TE header: {value.encode()!r}"
    wire = wire_of(mode, h2_refusal(send_headers, text))
    with pytest.raises(RequestValidationError, match="not sendable"):
        mode.run(lambda: wire.send(Request("GET", "https://library.test/")))


def test_an_older_h2_error_does_not_blame_the_server(mode):
    """A call made while handling one has it as the context of its own."""
    def refuse(request):
        try:
            raise ValueError("Missing mandatory Host: header")
        except ValueError as wrapped:
            raise httpx2.LocalProtocolError(str(wrapped)) from wrapped

    wire = wire_of(mode, refuse)
    try:
        receive_data("cannot receive data before headers")
    except H2Error:
        with pytest.raises(RequestValidationError, match="not sendable"):
            mode.run(lambda: wire.send(Request("GET", "https://library.test/")))


def test_a_request_queued_on_a_connection_h2_closed_is_not_at_fault(mode):
    """An answer h2 refuses closes the connection others wait to use."""
    wire = wire_of(mode, h2_refusal(
        send_headers,
        "Invalid input ConnectionInputs.SEND_HEADERS in state "
        "ConnectionState.CLOSED",
    ))
    with pytest.raises(TransportError, match="connection had ended"):
        mode.run(lambda: wire.send(Request("GET", "https://library.test/")))


@pytest.mark.parametrize("streamed", [False, True], ids=["whole", "stream"])
@pytest.mark.parametrize("method", ["GET", "POST"])
def test_a_redirect_to_an_address_with_no_origin_is_endpoints_error(
    mode, method, streamed,
):
    """httpx2 2.0 returns the 302, which is an error of its own."""
    wire    = wire_of(mode, lambda request: httpx2.Response(
        302, headers={"Location": ":a:SECRET@h.test/x"},
    ))
    library = mode.library(wire)
    kind    = mode.stream if streamed else dict
    with pytest.raises((TransportError, HTTPStatusError)) as caught:
        mode.run(lambda: library.request(method, "/x", kind))
    assert "SECRET" not in str(caught.value)


@pytest.mark.parametrize("streamed", [False, True], ids=["whole", "stream"])
def test_an_event_hooks_own_error_is_left_alone(mode, streamed):
    def refuse(request):
        raise ValueError("mine")

    async def refuse_later(request):
        refuse(request)

    hook = refuse if mode is BLOCKING else refuse_later
    wire = wire_of(
        mode, lambda request: httpx2.Response(200),
        event_hooks={"request": [hook]},
    )
    send = wire.stream if streamed else wire.send
    with pytest.raises(ValueError, match="^mine$"):
        mode.run(lambda: send(Request("GET", "https://library.test/")))


def test_a_slow_answer_times_out_and_is_repeated(send, server):
    server.requests.clear()
    with pytest.raises(EndpointTimeoutError) as caught:
        send(
            "GET", "/delay/9",
            settings = {"retry": RetryPolicy(max_attempts=2, base_delay=0.0)},
            options  = RequestOptions(timeout=0.5),
        )
    assert "timed out" in str(caught.value)
    # The server records each request in a thread that may not have run yet.
    limit = time.monotonic() + 5
    while len(server.requests) < 2 and time.monotonic() < limit:
        time.sleep(0.01)
    assert len(server.requests) == 2


@pytest.mark.parametrize("limits", [
    {"timeout": 1e10}, {"timeout": 10**400}, {"timeout": 2_147_484},
    {"deadline": 1e10, "timeout": None}, {"deadline": 1e10, "timeout": 1e10},
])
@pytest.mark.parametrize("per_call", [True, False], ids=["call", "client"])
def test_a_limit_longer_than_a_socket_holds_is_none(send, limits, per_call):
    given = (
        {"options": RequestOptions(**limits)} if per_call
        else {"settings": limits}
    )
    assert send("GET", "/get", **given)["method"] == "GET"


def test_a_deadline_ends_a_call_the_timeout_would_allow(send):
    with pytest.raises(DeadlineExceededError):
        send("GET", "/delay/9", options=RequestOptions(deadline=0.05))


@pytest.mark.parametrize("streamed", [False, True], ids=["whole", "stream"])
@pytest.mark.parametrize("deadline", [None, 9.0])
def test_a_body_that_does_not_decompress_is_asked_for_once(
    mode, streamed, deadline,
):
    sent, seen = [], []

    def answer(request):
        sent.append(request)
        return httpx2.Response(
            200, headers={"Content-Encoding": "gzip"},
            stream=httpx2.ByteStream(b"not gzip"),
        )

    library = mode.library(wire_of(mode, answer), {
        "retry":      RetryPolicy(max_attempts=3, base_delay=0.0),
        "deadline":   deadline,
        "on_attempt": seen.append,
    })

    def ask():
        if streamed:
            return mode.read(lambda: library.request("GET", "/x", mode.stream))
        return mode.run(lambda: library.request("GET", "/x", bytes))

    with pytest.raises(ResponseDecodingError, match="Content-Encoding") as caught:
        ask()
    assert isinstance(caught.value.__cause__, httpx2.DecodingError)
    assert (len(sent), len(seen)) == (1, 1)
    # A stream is reported when it opens.
    assert (seen[0].status, seen[0].error) == (
        (200, None) if streamed else (None, caught.value)
    )


# ── Redirects ────────────────────────────────────────────────────────────────

FOLLOWING = {"MAX_REDIRECTS": 3}


def test_redirects_are_followed_to_the_limit(send):
    echo = send("GET", "/redirect/3", attributes=FOLLOWING)
    assert echo["url"].endswith("/get")
    with pytest.raises(HTTPStatusError) as caught:
        send("GET", "/redirect/4", attributes=FOLLOWING)
    assert caught.value.status_code == 302


def test_a_303_is_followed_after_a_post_with_its_own_length(send):
    echo = send(
        "POST", "/see-other", body=b"12345", media_type="text/plain",
        headers={"Content-Length": "5"}, attributes=FOLLOWING,
    )
    assert (echo["method"], echo["data"]) == ("GET", "")


@pytest.mark.parametrize("auth", [
    BasicAuth("u", "s3cr3t"), BearerAuth("s3cr3t"),
    ApiKeyAuth("s3cr3t", "X-Own-Key"), ApiKeyAuth("s3cr3t", "key", "query"),
])
def test_no_credential_reaches_another_origin(send, auth):
    settings = {"auth": auth, "headers": {"Cookie": "s3cr3t"}}
    echo     = send(
        "GET", "/elsewhere", settings=settings, attributes=FOLLOWING,
    )
    sent = {name.lower() for name in echo["headers"]}
    assert "s3cr3t" not in str(echo)
    assert sent.isdisjoint({"authorization", "cookie", "x-own-key"})


# ── Logs ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["/get", "/status/404", "/dropped"])
def test_no_log_shows_a_query_or_a_password(send, server, caplog, path):
    with caplog.at_level(logging.DEBUG, logger="httpx2"):
        with caplog.at_level(logging.DEBUG, logger="endpoint"):
            try:
                send(
                    "GET", path,
                    params   = {"private": "s3cr3t"},
                    settings = {
                        "auth": ApiKeyAuth("s3cr3t", "key", "query"),
                        "host": server.url.replace("//", "//me:s3cr3t@"),
                    },
                )
            except (HTTPStatusError, TransportError) as exc:
                assert "s3cr3t" not in str(exc)
    assert caplog.records
    assert "s3cr3t" not in caplog.text


@pytest.mark.parametrize("url, shown", [
    # HTTPX drops an empty or default port, so its own URL tells less.
    ("http://user:/SECRET@h.test/x",         "http://..."),
    ("http://user:80/SECRET@h.test/x",       "http://..."),
    ("https://user:443/SECRET@h.test/x",     "https://..."),
    ("http://user:12/SECRET@h.test/x",       "http://..."),
    ("http://u:p@ss/SECRET@h.test/x",        "http://..."),
    ("http://user:SECRET@h.test/x",          "http://h.test/x"),
    ("http://a.test:80/x?e=SECRET@b",        "http://a.test/x"),
    ("https://a.test:8080/pkg?key=SECRET", "https://a.test:8080/pkg"),
    ("https://a.test/pkg@1.2",               "https://a.test/pkg@1.2"),
    ("https://a.test/x#access_token=SECRET", "https://a.test/x"),
    ("http://user:12#SECRET@h.test/x",       "http://user:12"),
])
@pytest.mark.parametrize("streamed", [False, True], ids=["whole", "stream"])
def test_httpxs_log_hides_what_an_error_hides(mode, caplog, url, shown, streamed):
    kind      = HTTPXTransport if mode is BLOCKING else AsyncHTTPXTransport
    transport = kind(transport=httpx2.MockTransport(
        lambda request: httpx2.Response(502),
    ))
    send = transport.stream if streamed else transport.send
    with caplog.at_level(logging.INFO, logger="httpx2"):
        mode.run(lambda: send(Request("GET", url)))
    [line] = caplog.messages
    assert line == f'HTTP Request: GET {shown} "HTTP/1.1 502 Bad Gateway"'


def test_httpxs_log_hides_the_url_of_a_request_an_auth_makes(mode, caplog):
    """An auth may send one of its own first, such as for a token."""
    class Login(httpx2.Auth):
        def auth_flow(self, request):
            yield httpx2.Request("POST", "http://user:12/SECRET@h.test/x")
            yield request

    kind      = HTTPXTransport if mode is BLOCKING else AsyncHTTPXTransport
    transport = kind(auth=Login(), transport=httpx2.MockTransport(
        lambda request: httpx2.Response(200),
    ))
    with caplog.at_level(logging.INFO, logger="httpx2"):
        mode.run(lambda: transport.send(Request("GET", "https://a.test/x")))
    assert "SECRET" not in caplog.text
    assert "https://a.test/x" in caplog.text


def test_an_applications_own_use_of_httpx_is_logged_as_before(send, server, caplog):
    with caplog.at_level(logging.INFO, logger="httpx2"):
        send("GET", "/get", params={"text": "hidden"})
        httpx2.get(f"{server.url}/get?text=shown")
    assert "text=shown" in caplog.text
    assert "hidden" not in caplog.text


# ── Caching ──────────────────────────────────────────────────────────────────

def test_a_cached_body_is_revalidated(send, server):
    server.requests.clear()
    cache = MemoryCache()
    for _ in range(2):
        body = send("GET", "/cache", settings={"cache": cache})
        assert body == {"cached": True}
    assert len(server.requests) == 2


# ── Connections ──────────────────────────────────────────────────────────────

ONE = httpx2.Limits(max_connections=1)


def test_the_head_of_a_stream_has_the_headers_that_came(mode, server):
    request = Request("GET", f"{server.url}/get")

    async def awaited() -> str:
        async with AsyncHTTPXTransport() as transport:
            async with await transport.stream(request) as stream:
                return stream.response.headers["content-type"]

    if mode is AWAITED:
        found = asyncio.run(awaited())
    else:
        with HTTPXTransport() as transport:
            with transport.stream(request) as stream:
                found = stream.response.headers["content-type"]
    assert found.startswith("application/json")


def test_a_stream_left_early_releases_its_connection(server):
    transport = HTTPXTransport(limits=ONE, timeout=2.0)
    with BLOCKING.client(host=server.url, transport=transport) as api:
        for _ in range(3):
            with api.request("GET", "/bytes/500000", BLOCKING.stream) as stream:
                assert next(iter(stream))
        assert api.request("GET", "/get", dict)["method"] == "GET"


def test_an_awaited_stream_left_early_releases_its_connection(server):
    async def go():
        transport = AsyncHTTPXTransport(limits=ONE, timeout=2.0)
        async with AWAITED.client(host=server.url, transport=transport) as api:
            for _ in range(3):
                opened = await api.request("GET", "/bytes/500000", AWAITED.stream)
                async with opened as stream:
                    async for chunk in stream:
                        assert chunk
                        break
            return await api.request("GET", "/get", dict)
    assert asyncio.run(go())["method"] == "GET"


def test_cancelling_a_call_releases_its_connection(server):
    async def go():
        transport = AsyncHTTPXTransport(limits=ONE, timeout=2.0)
        async with AWAITED.client(host=server.url, transport=transport) as api:
            server.waiting.clear()
            task = asyncio.create_task(api.request("GET", "/delay/9", dict))
            await asyncio.to_thread(server.waiting.wait, 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            return await api.request("GET", "/get", dict)
    assert asyncio.run(go())["method"] == "GET"


def test_threads_sharing_a_client_each_get_their_own_answer(server):
    with BLOCKING.client(host=server.url, auth=BearerAuth("t")) as api:
        def ask(number):
            return api.request("GET", "/get", dict, params={"n": number})["args"]
        with ThreadPoolExecutor(8) as pool:
            answers = list(pool.map(ask, range(40)))
    assert answers == [{"n": str(number)} for number in range(40)]


def test_tasks_sharing_a_client_each_get_their_own_answer(server):
    async def go():
        async with AWAITED.client(host=server.url) as api:
            return await asyncio.gather(*(
                api.request("GET", "/get", dict, params={"n": number})
                for number in range(40)
            ))
    answers = [echo["args"] for echo in asyncio.run(go())]
    assert answers == [{"n": str(number)} for number in range(40)]


# ── Lifetime ─────────────────────────────────────────────────────────────────

def test_a_transport_closes_only_the_client_it_made():
    borrowed = httpx2.Client()
    with HTTPXTransport(borrowed) as lent, HTTPXTransport() as own:
        assert lent.client is borrowed
    assert own.client.is_closed
    assert not borrowed.is_closed
    borrowed.close()


def test_an_awaited_transport_closes_only_the_client_it_made():
    async def go():
        borrowed = httpx2.AsyncClient()
        async with AsyncHTTPXTransport(borrowed) as lent:
            async with AsyncHTTPXTransport() as own:
                assert lent.client is borrowed
        assert own.client.is_closed
        assert not borrowed.is_closed
        await borrowed.aclose()
    asyncio.run(go())


def test_a_closed_transport_does_not_ask_for_a_lent_client(mode):
    request = Request("GET", "https://a.test/")

    async def awaited() -> None:
        transport = AsyncHTTPXTransport()
        await transport.close()
        await transport.send(request)

    with pytest.raises(ConfigurationError, match="closed$"):
        if mode is AWAITED:
            asyncio.run(awaited())
        else:
            transport = HTTPXTransport()
            transport.close()
            transport.send(request)


@pytest.mark.parametrize("kind", [HTTPXTransport, AsyncHTTPXTransport])
def test_a_transport_waits_half_a_minute_unless_told(kind):
    async def go():
        for options, seconds in (({}, 30.0), ({"timeout": 5.0}, 5.0)):
            transport = kind(**options)
            assert transport.client.timeout == httpx2.Timeout(seconds)
            closed = transport.close()
            if closed is not None:
                await closed
    asyncio.run(go())


def logged(send):
    @functools.wraps(send)
    def inner(*args, **kwargs):
        return send(*args, **kwargs)
    return inner


def logged_awaited(send):
    @functools.wraps(send)
    async def inner(*args, **kwargs):
        return await send(*args, **kwargs)
    return inner


class LoggedSends:
    @logged
    def send(self, request):
        return Response(200)

    def close(self):
        pass


class LoggedSendsAwaited:
    @logged_awaited
    async def send(self, request):
        return Response(200)

    async def close(self):
        pass


class WrapsBuiltin:
    """Its `send` claims to wrap something with no signature."""

    @functools.wraps(min)
    def send(self, request):
        return Response(200)

    def close(self):
        pass


@pytest.mark.parametrize("kind", [
    HTTPXTransport, AsyncHTTPXTransport, LoggedSends, LoggedSendsAwaited,
    WrapsBuiltin,
])
def test_a_transport_class_is_refused(mode, kind):
    with pytest.raises(ConfigurationError, match=f"{kind.__name__} is a class"):
        mode.client(host="https://a.test", transport=kind)


class ClassSends:
    @staticmethod
    def send(request):
        return Response(200)

    @staticmethod
    def close():
        pass


class ClassSendsAwaited:
    @classmethod
    async def send(cls, request):
        return Response(200)

    @classmethod
    async def close(cls):
        pass


def test_a_class_that_sends_without_an_instance_is_a_transport(mode):
    kind = ClassSends if mode is BLOCKING else ClassSendsAwaited
    api  = mode.client(host="https://a.test", transport=kind)
    assert mode.run(lambda: api.request("GET", "/", bytes)) == b""


def supplying(place):
    """Return a decorator giving `send` one argument beside the request."""
    def decorate(send):
        @functools.wraps(send)
        def inner(request):
            if place == "first":
                return send("given", request)
            if place == "last":
                return send(request, "given")
            return send(request, given="given")
        return inner
    return decorate


def supplying_awaited(place):
    def decorate(send):
        @functools.wraps(send)
        async def inner(request):
            return await supplying(place)(send)(request)
        return inner
    return decorate


@pytest.mark.parametrize("place", ["first", "last", "keyword"])
def test_a_class_whose_decorator_supplies_an_argument_is_a_transport(mode, place):
    def send(*args, **kwargs):
        return Response(200)

    def named_first(given, request):
        return send()

    def named_after(request, given):
        return send()

    async def named_first_awaited(given, request):
        return send()

    async def named_after_awaited(request, given):
        return send()

    if mode is BLOCKING:
        plain = named_first if place == "first" else named_after
        kind  = type("Given", (ClassSends,), {"send": supplying(place)(plain)})
    else:
        plain = named_first_awaited if place == "first" else named_after_awaited
        kind  = type(
            "Given", (ClassSendsAwaited,),
            {"send": supplying_awaited(place)(plain)},
        )
    api = mode.client(host="https://a.test", transport=kind)
    assert mode.run(lambda: api.request("GET", "/", bytes)) == b""


@pytest.mark.parametrize("kind", [HTTPXTransport, AsyncHTTPXTransport])
def test_each_transport_adds_the_log_filter(kind):
    logger = logging.getLogger("httpx2")
    logger.removeFilter(FILTER)
    transport = kind()
    assert FILTER in logger.filters
    closed = transport.close()
    if closed is not None:
        asyncio.run(closed)


@pytest.mark.parametrize("make, own, other", [
    (HTTPXTransport, httpx2.Client, httpx2.AsyncClient),
    (AsyncHTTPXTransport, httpx2.AsyncClient, httpx2.Client),
])
def test_a_lent_client_is_the_right_kind_and_comes_alone(make, own, other):
    lent = own()
    with pytest.raises(ConfigurationError, match="given with http2, timeout,"):
        make(lent, timeout=1.0, http2=True)
    with pytest.raises(ConfigurationError, match=rf"not an httpx2\.{own.__name__};"):
        make(other())
    transport = make(lent)
    assert transport.client is lent and not transport.owns_client


def test_many_transports_add_one_log_filter():
    logger = logging.getLogger("httpx2")
    HTTPXTransport().close()
    before = len(logger.filters)
    HTTPXTransport().close()
    assert len(logger.filters) == before


def test_a_requests_own_timeout_replaces_the_clients():
    seen    = []
    session = httpx2.Client(
        timeout   = 9.0,
        transport = httpx2.MockTransport(
            lambda request: seen.append(request.extensions["timeout"]["read"])
            or httpx2.Response(200),
        ),
    )
    with session:
        transport = HTTPXTransport(session)
        transport.send(Request("GET", "https://a.test/"))
        transport.send(Request("GET", "https://a.test/", timeout=1.5))
    assert seen == [9.0, 1.5]


def test_a_response_with_no_time_reads_as_none():
    """HTTPX raises for one still open."""
    unread = httpx2.Response(200, stream=httpx2.ByteStream(b""))
    assert read_elapsed(unread) is None


@pytest.mark.parametrize("streamed", [False, True])
@pytest.mark.parametrize("length", ["1", "100", "x", "6, 7"])
def test_a_wrong_content_length_is_refused(mode, server, length, streamed):
    request = Request(
        "POST", f"{server.url}/post", content=b"abcdef",
        headers={"Content-Length": length},
    )

    async def awaited() -> None:
        async with AsyncHTTPXTransport() as transport:
            send = transport.stream if streamed else transport.send
            await send(request)

    with pytest.raises(RequestValidationError, match="Content-Length"):
        if mode is AWAITED:
            asyncio.run(awaited())
        else:
            with HTTPXTransport() as transport:
                send = transport.stream if streamed else transport.send
                send(request)


@pytest.mark.parametrize("coding", ["gzip", "gzip, chunked", "identity"])
def test_a_transfer_encoding_that_cannot_be_sent_is_refused(send, coding):
    with pytest.raises(RequestValidationError, match="Transfer-Encoding"):
        send("GET", "/get", headers={"Transfer-Encoding": coding})


def test_a_refused_header_naming_content_length_is_not_blamed_on_the_body(send):
    """h11 quotes the header, in words the wrong-length message also has."""
    with pytest.raises(RequestValidationError, match="line break"):
        send("GET", "/get", headers={"X-A": "content-length\n"})


@pytest.mark.parametrize("url", [
    "http://user:sesame/x@h.test/x",
    "http://user:sesame#x@h.test/x",
    "http://user:sesame?x@h.test/x",
    "sesame:x@h.test/x",
])
def test_a_refused_url_does_not_show_its_credentials(mode, url):
    async def awaited() -> None:
        async with AsyncHTTPXTransport() as transport:
            await transport.send(Request("GET", url))

    with pytest.raises((RequestValidationError, TransportError)) as caught:
        if mode is AWAITED:
            asyncio.run(awaited())
        else:
            with HTTPXTransport() as transport:
                transport.send(Request("GET", url))
    # The traceback quotes lines of this test, none of which hold the URL.
    shown = "".join(traceback.format_exception(caught.value))
    assert "sesame" not in shown.lower()
    assert caught.value.__cause__ is None


def test_a_url_httpx_cannot_send_is_refused(send):
    with pytest.raises(RequestValidationError, match="not sendable"):
        send("GET", "https://library.test:port/")


# ── What the guides recommend ────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["/cache", "/flaky/traced"])
def test_a_trace_header_added_by_httpx_is_sent_and_keeps_the_cache(
    mode, server, path,
):
    sent = []

    def inject(request):
        request.headers["traceparent"] = f"00-{len(sent)}"
        sent.append(dict(request.headers))

    async def inject_async(request):
        inject(request)

    is_blocking = mode is BLOCKING
    hook        = inject if is_blocking else inject_async
    kind        = HTTPXTransport if is_blocking else AsyncHTTPXTransport
    api         = mode.client(
        host      = server.url,
        transport = kind(event_hooks={"request": [hook]}),
        retry     = RetryPolicy(base_delay=0.0),
        cache     = MemoryCache(),
    )
    server.failures.clear()

    async def go():
        async with api:
            return [await api.request("GET", path, dict) for _ in range(2)]

    if is_blocking:
        with api:
            found = [api.request("GET", path, dict) for _ in range(2)]
    else:
        found = asyncio.run(go())
    assert [each["traceparent"] for each in sent] == [
        f"00-{number}" for number in range(len(sent))
    ]
    if path == "/cache":
        assert found == [{"cached": True}] * 2
        assert sent[1]["if-none-match"] == '"v1"'
    else:
        assert len(sent) == 4


def test_clients_sharing_a_pool_close_apart_and_share_no_cookie(server):
    jar = CookieJar(DefaultCookiePolicy(allowed_domains=[]))
    with httpx2.Client(cookies=jar) as pool:
        def client(name):
            return BLOCKING.client(
                host      = server.url,
                auth      = BearerAuth(name),
                transport = HTTPXTransport(pool),
            )

        first, second = client("first"), client("second")
        before = server.connections
        first.request("GET", "/set-cookie", bytes)
        first.close()
        echo = second.request("GET", "/get", dict)
        assert echo["headers"]["Authorization"] == "Bearer second"
        assert "Cookie" not in echo["headers"]
        assert server.connections == before + 1
