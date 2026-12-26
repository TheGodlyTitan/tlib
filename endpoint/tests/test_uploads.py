"""Covers request bodies read as they are sent, over a loopback socket."""
from __future__ import annotations
from tempfile import NamedTemporaryFile, TemporaryFile
from typing import Annotated, BinaryIO
import asyncio
import socket
import time
import io

import httpx2
import pytest

from endpoint import (
    AsyncHTTPXTransport,
    DeadlineExceededError,
    InternalServerError,
    RequestEncodingError,
    AsyncResource,
    HTTPStatusError,
    HTTPXTransport,
    AsyncClient,
    MemoryCache,
    RetryPolicy,
    operation,
    Resource,
    Client,
    mount,
    Body,
)
from endpoint.testing import Route

from library import AWAITED, BLOCKING
from loopback import LoopbackServer


NDJSON = "application/x-ndjson"
LINES  = b'{"id": 1}\n{"id": 2}\n'


@pytest.fixture(scope="module")
def server():
    with LoopbackServer() as running:
        yield running


def put(mode, url, body, media=NDJSON, method="PUT", path="/put", **settings):
    """Send `body` in either mode and return httpbin's echo of it."""
    if mode is BLOCKING:
        with mode.client(host=url, **settings) as api:
            return api.request(method, path, dict, body=body, media_type=media)

    async def go():
        async with mode.client(host=url, **settings) as api:
            return await api.request(
                method, path, dict, body=body, media_type=media,
            )
    return asyncio.run(go())


# "text/csv" has a codec, which must not be handed a file.
@pytest.mark.parametrize("media", [NDJSON, "text/csv", "application/json"])
def test_a_file_is_sent_whole_with_its_length(mode, server, media):
    echo = put(mode, server.url, io.BytesIO(b'{"id": 1}'), media)
    assert echo["data"] == '{"id": 1}'
    assert echo["headers"]["Content-Length"] == "9"
    assert echo["headers"]["Content-Type"] == media


def test_a_file_longer_than_one_chunk_arrives_in_order(mode, server):
    content = b"".join(b"%07d\n" % i for i in range(20_000))
    assert put(mode, server.url, io.BytesIO(content))["data"].encode() == content


@pytest.mark.parametrize("opened", [TemporaryFile, NamedTemporaryFile])
def test_a_file_is_sent_from_where_it_was_left(mode, server, opened):
    with opened() as file:
        file.write(b"skipped" + LINES)
        file.seek(7)
        assert put(mode, server.url, file)["data"].encode() == LINES


def drained(mode, make, **settings):
    """Return the one call a mock transport records for a body."""
    transport = mode.mock(routes=[Route.json("PUT", "/x", {})])
    library   = mode.library(transport, settings)
    mode.run(lambda: library.request(
        "PUT", "/x", dict, body=make(), media_type=NDJSON,
    ))
    return transport.last


async def lines_async():
    yield b"a\n"
    yield b"b\n"


def test_an_iterator_is_sent_a_chunk_at_a_time(mode):
    assert drained(mode, lambda: iter([b"a\n", b"b\n"])).content == b"a\nb\n"
    assert drained(mode, lambda: io.BytesIO(LINES)).content == LINES


def test_an_async_iterator_needs_an_async_client():
    assert drained(AWAITED, lines_async).content == b"a\nb\n"
    with pytest.raises(RequestEncodingError, match="blocking client"):
        drained(BLOCKING, lines_async)


@pytest.mark.parametrize("make", [
    lambda: iter([b"a\n", b"b\n"]), lines_async,
], ids=["iterator", "async"])
def test_an_iterator_goes_out_chunked_on_a_socket(mode, make):
    if mode is BLOCKING and make is lines_async:
        pytest.skip("a blocking client cannot await")
    seen = []

    def answer(request):
        seen.append((dict(request.headers), request.content))
        return httpx2.Response(200, json={})

    async def answer_async(request):
        await request.aread()
        return answer(request)

    def answer_sync(request):
        request.read()
        return answer(request)

    if mode is BLOCKING:
        lent = httpx2.Client(transport=httpx2.MockTransport(answer_sync))
        api  = mode.client(transport=HTTPXTransport(lent))
        api.request("PUT", "/x", dict, body=make(), media_type=NDJSON)
        lent.close()
    else:
        async def go():
            async with httpx2.AsyncClient(
                transport=httpx2.MockTransport(answer_async),
            ) as lent:
                api = mode.client(transport=AsyncHTTPXTransport(lent))
                await api.request(
                    "PUT", "/x", dict, body=make(), media_type=NDJSON,
                )
        asyncio.run(go())
    (headers, content), = seen
    assert content == b"a\nb\n"
    assert headers["transfer-encoding"] == "chunked"
    assert "content-length" not in headers


@pytest.mark.parametrize("make", [
    lambda: io.StringIO("text"), lambda: iter(["text"]),
], ids=["file", "iterator"])
def test_text_is_refused(mode, server, make):
    with pytest.raises(RequestEncodingError):
        put(mode, server.url, make())


def test_a_body_read_once_is_never_sent_twice(mode):
    transport = mode.mock(routes=[Route("PUT", "/x", 503)])
    library   = mode.library(transport, {
        "retry": RetryPolicy(base_delay=0.0), "cache": MemoryCache(),
    })
    with pytest.raises(InternalServerError):
        mode.run(lambda: library.request(
            "PUT", "/x", dict, body=io.BytesIO(LINES), media_type=NDJSON,
        ))
    assert len(transport.calls) == 1


def test_a_redirected_get_does_not_send_an_emptied_body(mode):
    transport = mode.mock(routes=[
        Route("GET", "/x", 307, headers={"Location": "/y"}),
        Route.json("GET", "/y", {}),
    ])
    library = mode.library(
        transport, {"cache": MemoryCache()}, MAX_REDIRECTS=3,
    )
    with pytest.raises(HTTPStatusError) as caught:
        mode.run(lambda: library.request(
            "GET", "/x", dict, body=io.BytesIO(LINES), media_type=NDJSON,
        ))
    assert caught.value.status_code == 307
    assert len(transport.calls) == 1


def test_an_upload_ends_at_the_deadline(mode):
    def endless():
        while True:
            time.sleep(0.02)
            yield b"x"

    # It accepts the connection and never answers.
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url     = f"http://127.0.0.1:{silent.getsockname()[1]}"
        started = time.monotonic()
        with pytest.raises(DeadlineExceededError):
            put(mode, url, endless(), deadline=0.2)
        assert time.monotonic() - started < 2


class Imports(Resource[dict]):
    @operation.put("/x")
    def upload(
        self, body: Annotated[BinaryIO, Body(media_type=NDJSON)],
    ) -> dict: ...


class AsyncImports(AsyncResource[dict]):
    @operation.put("/x")
    async def upload(
        self, body: Annotated[BinaryIO, Body(media_type=NDJSON)],
    ) -> dict: ...


class Api(Client):
    HOST = "https://bulk.test"

    @mount()
    def imports(self) -> Imports: ...


class AsyncApi(AsyncClient):
    HOST = "https://bulk.test"

    @mount()
    def imports(self) -> AsyncImports: ...


def test_an_operation_declares_a_file_as_its_body(mode):
    transport = mode.mock(routes=[Route.json("PUT", "/x", {})])
    api       = (Api if mode is BLOCKING else AsyncApi)(transport=transport)
    mode.run(lambda: api.imports.upload(io.BytesIO(LINES)))
    assert transport.last.content == LINES
