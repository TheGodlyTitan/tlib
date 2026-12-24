"""Covers calls that go wrong: what is raised, and what is released."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
import asyncio
import json

import pytest

from endpoint import (
    ResponseValidationError,
    ResponseDecodingError,
    InternalServerError,
    RequestEncodingError,
    RequestValidationError,
    TransportError,
    MsgspecAdapter,
    StdlibAdapter,
    RetryPolicy,
    CSVCodec,
    XMLCodec,
    Response,
)
from endpoint.testing import Route

from library import AWAITED, BLOCKING, Book, Library
from loopback import LoopbackServer


FAST = RetryPolicy(max_attempts=3, base_delay=0.0)
BUSY = Route("GET", "/books/1", 503)


class Refused(Exception):
    """Raised by a caller's own hook."""


def refuse(*_: Any) -> Any:
    raise Refused


@pytest.fixture(scope="module")
def server():
    with LoopbackServer() as running:
        yield running


# ── Streams ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("status, options, attributes", [
    (200, {"on_response": refuse}, {}),
    (503, {"retry": RetryPolicy(reset_after=refuse)}, {}),
    (403, {"retry": RetryPolicy()}, {"ERRORS": {403: refuse}}),
], ids=["on_response", "reset_after", "error rule"])
def test_a_stream_is_closed_when_the_callers_code_raises(
    mode, status, options, attributes,
):
    transport = mode.mock(Route("GET", "/books/1/text", status, b"x" * 3000))
    library   = mode.library(transport, options, **attributes)
    with pytest.raises(Refused):
        mode.run(lambda: library.books.text(1))
    assert [stream.closed for stream in transport.streams] == [True]


def test_reading_a_closed_stream_raises_the_frameworks_error(server):
    with Library(host=server.url) as library:
        stream = library.request("GET", "/bytes/9000", BLOCKING.stream)
        stream.close()
        with pytest.raises(TransportError):
            stream.read()


def test_reading_a_closed_awaited_stream_raises_the_frameworks_error(server):
    async def go():
        async with AWAITED.client(host=server.url) as library:
            stream = await library.request("GET", "/bytes/9000", AWAITED.stream)
            await stream.close()
            with pytest.raises(TransportError):
                await stream.read()
    asyncio.run(go())


# ── Retries ──────────────────────────────────────────────────────────────────

def test_a_method_reads_the_same_in_any_case(mode):
    """HTTPX sends it upper-case, so the engine must judge it so too."""
    moved     = Route("GET", "/old", 302, b"", {"Location": "/books/1"})
    transport = mode.mock(moved, Route.json("GET", "/books/1", {"id": 1}))
    library   = mode.library(transport, MAX_REDIRECTS=1)
    assert mode.run(lambda: library.request("get", "/old", Book)) == Book(1)


def test_backoff_has_no_last_attempt_it_can_compute():
    policy = RetryPolicy(max_attempts=10_000, max_delay=5.0)
    assert 0 <= policy.next_delay(5_000, None) <= 5.0


# ── Bodies ───────────────────────────────────────────────────────────────────

DEEP_JSON = b"[" * 200_000
DEEP_XML  = b"<a>" * 50_000 + b"</a>" * 50_000


@pytest.mark.parametrize("read", [
    lambda: Response(200, {}, DEEP_JSON).json(),
    lambda: StdlibAdapter().decode(DEEP_JSON, list),
    lambda: MsgspecAdapter().decode(DEEP_JSON, list),
    lambda: XMLCodec().decode(DEEP_XML),
], ids=["response", "stdlib", "msgspec", "xml"])
def test_a_body_nested_too_deeply_is_a_decoding_error(read):
    with pytest.raises(ResponseDecodingError):
        read()


def test_a_failure_with_a_hostile_body_is_still_reported(mode):
    broken  = Route("GET", "/books/1", 500, DEEP_JSON)
    library = mode.library(mode.mock(broken))
    with pytest.raises(InternalServerError) as caught:
        mode.run(lambda: library.books.get(1))
    assert caught.value.body is None


@dataclass
class Shelf:
    size:   int
    inside: Any = None

    def __post_init__(self) -> None:
        if self.size < 0:
            raise ValueError("a shelf holds something")


@pytest.mark.parametrize("body, target", [
    ({"size": -1}, Shelf),
    ([{"unhashable": 1}], set[dict]),
])
def test_a_value_its_own_type_refuses_is_a_validation_error(body, target):
    with pytest.raises(ResponseValidationError):
        StdlibAdapter().decode(json.dumps(body).encode(), target)


# ── Requests ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("rows", [5, [1], [[1]]])
def test_rows_that_are_not_mappings_are_an_encoding_error(rows):
    with pytest.raises(RequestEncodingError):
        CSVCodec().encode(rows)


LONE_SURROGATE = "\ud800"


def test_text_that_has_no_bytes_is_refused_in_a_path(mode):
    library = mode.library(mode.mock())
    with pytest.raises(RequestValidationError):
        mode.run(lambda: library.books.get(LONE_SURROGATE))


@pytest.mark.parametrize("body, media", [
    ({"q": LONE_SURROGATE}, "application/x-www-form-urlencoded"),
    ([{"q": LONE_SURROGATE}], "text/csv"),
    (LONE_SURROGATE, "text/plain"),
])
def test_text_that_has_no_bytes_is_refused_in_a_body(mode, body, media):
    library = mode.library(mode.mock())
    with pytest.raises(RequestEncodingError):
        mode.run(lambda: library.request(
            "POST", "/books", dict, body=body, media_type=media,
        ))
