"""The receiver: the signature, the socket, and what the port refuses.

The receiver binds to a local socket on port 0. These tests exercise the
original request bytes, response ordering, redelivery and request limits
over that connection.

Nothing here reaches the API. Parsing is in test_models.py; registration
and what an event costs in test_dispatch.py.
"""
from __future__ import annotations
import asyncio
import hashlib
import hmac
import json
import time

import pytest

from scrydex.errors import WebhookSignatureError
from scrydex.events import receiver as receiver_module
from scrydex.events import WebhookReceiver
from scrydex.lib import PriceType


SECRET = "whsec_test_secret_not_a_real_one"
PATH   = "/scrydex"


def body(name: str, *expansion_ids: str, id: str = "evt_1") -> bytes:
    """A delivery body, as the API documents it."""
    return json.dumps(
        {
            "id": id,
            "name": name,
            "data": {"expansion_ids": list(expansion_ids)},
        },
    ).encode()


def sign(
    raw: bytes,
    *,
    secret: str          = SECRET,
    when:   float | None = None,
) -> dict:
    """The headers Scrydex sends with `raw`."""
    timestamp = str(int(time.time() if when is None else when))
    digest = hmac.new(
        secret.encode(), timestamp.encode() + b"." + raw, hashlib.sha256,
    ).hexdigest()
    return {"X-Scrydex-Signature": f"t={timestamp},v1={digest}"}


RAW_PRICES    = "pokemon.expansions.prices.raw_updated"
GRADED_PRICES = "pokemon.expansions.prices.graded_updated"
POP_REPORTS   = "pokemon.expansions.pop_reports.updated"


# Signature verification


@pytest.fixture
def receiver():
    """Build a receiver for signature checks without starting a server."""
    async def dispatch(event):
        """Accept a verified event without recording it."""
        pass

    return WebhookReceiver(SECRET, PATH, dispatch)


def test_a_signed_delivery_verifies(receiver):
    """Accept the documented signature header for the original body."""
    raw = body(RAW_PRICES, "base1")

    receiver.verify(raw, sign(raw))


def test_the_signature_is_over_the_bytes_that_arrived(receiver):
    """
    Re-serialising the JSON changes the bytes, so a receiver that
    verified a re-encoded copy would verify anything.
    """
    raw          = body(RAW_PRICES, "base1")
    headers      = sign(raw)
    reserialized = json.dumps(json.loads(raw), indent=2).encode()

    receiver.verify(raw, headers)
    with pytest.raises(WebhookSignatureError):
        receiver.verify(reserialized, headers)


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-Scrydex-Signature": "nonsense"},
        {"X-Scrydex-Signature": "t=123"},
        {"X-Scrydex-Signature": "t=notanumber,v1=abc"},
    ],
)
def test_a_malformed_signature_is_refused(receiver, headers):
    """Reject missing fields and an invalid timestamp in the header."""
    with pytest.raises(WebhookSignatureError):
        receiver.verify(body(RAW_PRICES), headers)


def test_a_wrong_secret_is_refused(receiver):
    """Reject a signature made with a different signing secret."""
    raw = body(RAW_PRICES, "base1")

    with pytest.raises(WebhookSignatureError, match="digest"):
        receiver.verify(raw, sign(raw, secret="whsec_someone_elses"))


def test_a_stale_timestamp_is_refused(receiver):
    """What stops a body captured off the wire being replayed forever."""
    raw = body(RAW_PRICES, "base1")

    with pytest.raises(WebhookSignatureError, match="tolerance"):
        receiver.verify(raw, sign(raw, when=time.time() - 3600))


def test_headers_are_found_whatever_case_they_arrive_in(receiver):
    """`parse` is public and takes a framework's own header mapping."""
    raw    = body(RAW_PRICES, "base1")
    header = sign(raw)["X-Scrydex-Signature"]

    receiver.verify(raw, {"x-scrydex-signature": header})
    receiver.verify(raw, {"X-SCRYDEX-SIGNATURE": header})


# The receiver, over a real socket


class Delivered:
    """Records what reached the handlers, and when."""

    def __init__(self):
        self.events  = []
        self.arrived = asyncio.Event()

    async def __call__(self, event):
        self.events.append(event)
        self.arrived.set()


async def post(port, raw, headers, *, path=PATH, method="POST"):
    """One request over a real connection, and the status it got back."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)

    lines = [f"{method} {path} HTTP/1.1", "Host: localhost"]
    lines += [f"{name}: {value}" for name, value in headers.items()]
    lines += [f"Content-Length: {len(raw)}", "", ""]
    writer.write("\r\n".join(lines).encode() + raw)
    await writer.drain()

    status_line = await reader.readuntil(b"\r\n")
    writer.close()
    return int(status_line.split()[1])


async def serving(delivered):
    """A receiver bound to a free port, and the port it got."""
    receiver = WebhookReceiver(SECRET, PATH, delivered)
    server = await asyncio.start_server(
        receiver._handle, "127.0.0.1", 0,
    )
    port = server.sockets[0].getsockname()[1]
    return receiver, server, port


async def test_a_signed_delivery_is_accepted_and_dispatched():
    """Acknowledge a valid POST and deliver the parsed price update."""
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        raw    = body(RAW_PRICES, "base1")
        status = await post(port, raw, sign(raw))

        assert status == 200
        # Dispatch runs in the background after the response is written.
        await asyncio.wait_for(delivered.arrived.wait(), timeout=2)

    assert [event.id for event in delivered.events] == ["evt_1"]
    assert delivered.events[0].type is PriceType.RAW


async def test_an_unsigned_delivery_is_refused_and_never_dispatched():
    """Return 401 for missing and invalid signatures without dispatching."""
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        raw = body(RAW_PRICES, "base1")
        assert await post(port, raw, {}) == 401
        assert (
            await post(port, raw, {"X-Scrydex-Signature": "t=1,v1=ff"})
            == 401
        )

    assert delivered.events == []


async def test_a_redelivery_is_answered_but_handled_once():
    """
    Scrydex retries up to four times, so the same event can arrive
    twice. The second one still gets a `200` -- answering anything else
    would only earn another retry.
    """
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        raw     = body(RAW_PRICES, "base1", id="evt_repeat")
        headers = sign(raw)

        assert await post(port, raw, headers) == 200
        await asyncio.wait_for(delivered.arrived.wait(), timeout=2)
        assert await post(port, raw, headers) == 200

    assert [event.id for event in delivered.events] == ["evt_repeat"]


async def test_another_route_and_another_method_are_refused():
    """Reject the wrong route or method and accept a trailing slash."""
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        raw     = body(RAW_PRICES, "base1")
        headers = sign(raw)

        assert await post(port, raw, headers, path="/admin") == 404
        assert await post(port, raw, headers, method="GET") == 405
        # A trailing slash is not the difference between a delivery and
        # a 404.
        assert await post(port, raw, headers, path=PATH + "/") == 200

    assert delivered.events != []


async def test_a_signed_body_that_is_not_an_event_is_a_400():
    """Return 400 when an authenticated request has no event payload."""
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        raw = b'{"nothing": "useful"}'
        assert await post(port, raw, sign(raw)) == 400

    assert delivered.events == []


# What the port refuses before a signature


async def speak(port, lines, raw=b""):
    """
    A request written as the literal lines given, and its status.

    `post` builds a well-formed delivery; this builds whatever shape a
    test needs, which for the limits below means one no delivery sends.
    """
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write("\r\n".join([*lines, "", ""]).encode() + raw)
    await writer.drain()
    try:
        status_line = await reader.readuntil(b"\r\n")
    finally:
        writer.close()
    return int(status_line.split()[1])


async def until(predicate):
    """Wait for `predicate`, so a limit that never fires fails the test."""
    async def wait():
        while not predicate():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(wait(), timeout=2)


async def test_too_many_header_lines_are_refused_before_the_route():
    """
    The header block is read before the route check, so the cap on it is
    the only thing standing between an unauthenticated peer and this
    process's memory. A 404 here would mean the headers were read first.
    """
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        over  = receiver_module.MAX_HEADER_LINES + 1
        lines = ["POST /admin HTTP/1.1"]
        lines += [f"X-Filler-{n}: x" for n in range(over)]
        assert await speak(port, lines) == 431

    assert delivered.events == []


async def test_a_header_block_over_the_byte_cap_is_refused():
    """Few enough lines to pass the count cap, too many bytes."""
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        filler = "x" * 1024
        lines  = [f"POST {PATH} HTTP/1.1"]
        lines += [f"X-Filler-{n}: {filler}" for n in range(20)]
        assert await speak(port, lines) == 431

    assert delivered.events == []


async def test_a_connection_that_sends_nothing_is_dropped(monkeypatch):
    """
    Slowloris: without the read timeout, a peer that opens a connection
    and says nothing holds a task for the lifetime of the process.
    """
    monkeypatch.setattr(receiver_module, "READ_TIMEOUT", 0.1)
    delivered = Delivered()
    _, server, port = await serving(delivered)

    async with server:
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"POST /scrydex HTTP/1.1\r\n")
        await writer.drain()

        # Unanswered and closed: there is no request to answer.
        assert await asyncio.wait_for(reader.read(), timeout=2) == b""
        writer.close()

    assert delivered.events == []


async def test_only_so_many_connections_are_read_at_once(monkeypatch):
    """Refuse excess connections and resume service when a slot opens."""
    monkeypatch.setattr(receiver_module, "MAX_CONNECTIONS", 2)
    delivered = Delivered()
    receiver, server, port = await serving(delivered)

    async with server:
        held = [
            await asyncio.open_connection("127.0.0.1", port)
            for _ in range(2)
        ]
        await until(lambda: len(receiver._live) == 2)

        # The third is closed without being read.
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        assert await asyncio.wait_for(reader.read(), timeout=2) == b""
        writer.close()

        for _, holder in held:
            holder.close()
        await until(lambda: not receiver._live)

        # And the port is serving again once they are gone.
        raw = body(RAW_PRICES, "base1")
        assert await post(port, raw, sign(raw)) == 200
