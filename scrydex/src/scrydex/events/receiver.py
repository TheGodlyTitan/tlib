"""The listener that turns a POST into an `Event`, and proves it is ours.

Three things happen here, in this order:

1. Verify. A delivery that cannot be proved to come from Scrydex is
   answered 401 and never parsed. The port is public, so this is a trust
   boundary and nothing past it runs on unverified bytes.
2. Answer. The 200 is written as soon as the event is parsed, before a
   handler runs, so a slow handler does not become a redelivery.
3. Dispatch. Handlers run on a background task, after the socket is done
   with.

The server is `asyncio.start_server` and a few lines of HTTP/1.1: one
route, one method, a small JSON body with a ``Content-Length``, and
every other request shape gets a status code and nothing else.

Because step 1 is a trust boundary, everything read before it is capped:
the header block by line and by byte, the body by byte, the connection
by how long it has to arrive and how many peers are mid-request at once.
Each limit is a constant below.

Notes
-----
No chunked bodies, no keep-alive and no TLS. A delivery that needs them
wants a real server in front, with `BaseClient.parse` behind it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import suppress
from collections import deque
import hashlib
import asyncio
import logging
import hmac

from scrydex.errors import WebhookSignatureError
from scrydex.utils import utcnow

from .models import parse_event

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        Coroutine,
        Callable,
        Mapping,
    )
    from .models import Event

    EventDispatch = Callable[[Event], Coroutine[Any, Any, None]]


__all__ = (
    "WebhookReceiver",
    "SIGNATURE_HEADER",
)


LOG = logging.getLogger(__name__)


SIGNATURE_HEADER = "x-scrydex-signature"
"""The header carrying the delivery signature, lowercased for lookup."""

TOLERANCE_SECONDS = 300
"""How far a delivery's timestamp may be from now, in seconds.

This is what the signature exists to bound: a body and signature
captured off the wire stop being usable after it. Wide enough that
ordinary clock skew between two machines is not a rejection.
"""

MAX_BODY_BYTES = 64 * 1024
"""The largest delivery body that will be read, in bytes.

A payload is an ID, a name and a list of expansion IDs. The cap is what
stops an unauthenticated POST from asking this process to buffer
whatever it likes, and it is checked before a single byte of body is
read.
"""

MAX_HEADER_LINES = 64
"""How many header lines will be read before the connection is refused.

The cap is what stops an unauthenticated POST from growing this
process's memory one header at a time.
"""

MAX_HEADER_BYTES = 16 * 1024
"""The largest header block that will be read, in bytes, across every
line."""

READ_TIMEOUT = 10.0
"""How many seconds a connection has to deliver a whole request.

Without this a peer that opens a connection and sends nothing holds a
task forever.
"""

MAX_CONNECTIONS = 32
"""How many connections are read at once.

Beyond this the newest is closed unanswered, which costs a redelivery
rather than an event, because Scrydex retries.
"""

SEEN_LIMIT = 1024
"""How many delivered event IDs are remembered, for duplicate detection.

A retry arrives within minutes of the delivery it repeats, so
forgetting the oldest costs at worst one handler running twice.

Notes
-----
Held in memory, so a restart forgets what it answered.
"""


class WebhookReceiver:
    """Verifies, parses and dispatches the deliveries arriving on one
    port.

    Built by `BaseClient` and reachable through it. `parse` and the
    client's `dispatch` are the two halves on their own, for a caller
    who already has a web framework and wants only the verification and
    the handlers.

    Parameters
    ----------
    secret : `str`
        The signing secret, starting ``whsec_``. Used whole, as the
        dashboard gives it.
    path : `str`
        The one route that answers. Anything else is a 404.
    dispatch : `Callable[[Event], Awaitable[None]]`
        Called with each new event, after the response is written.
    """

    def __init__(
        self,
        secret:   str,
        path:     str,
        dispatch: EventDispatch,
    ) -> None:
        self._secret   = secret.encode()
        self._path     = path
        self._dispatch = dispatch
        # A deque beside a set: the set answers "seen?" in constant time
        # and the deque says which one to forget next.
        self._seen: set[str] = set()
        self._order: deque[str] = deque()
        # Background dispatch tasks, held so the loop cannot collect one
        # mid-flight. A task that finishes removes itself.
        self._tasks: set[asyncio.Task[None]] = set()
        # Connections currently being read, counted against
        # `MAX_CONNECTIONS`. A finished one removes itself.
        self._live: set[asyncio.StreamWriter] = set()

    # Verification

    def verify(self, body: bytes, headers: Mapping[str, str]) -> None:
        """Prove a delivery came from Scrydex, or raise.

        Computes HMAC-SHA256 over ``timestamp + "." + body`` and
        compares it to the header in constant time. The raw body is used
        and never a re-serialised copy of it: re-encoding JSON changes
        the bytes, and the signature is over the bytes.

        Parameters
        ----------
        body : `bytes`
            The raw request body, exactly as it arrived.
        headers : `Mapping[str, str]`
            The request headers, looked up case-insensitively.

        Raises
        ------
        `WebhookSignatureError`
            For a missing, malformed, stale or wrong signature. One
            exception for all of them, the answer being 401 either way.
        """
        header = lookup(headers, SIGNATURE_HEADER)
        if not header:
            raise WebhookSignatureError(f"no {SIGNATURE_HEADER} header")

        parts = dict(
            piece.split("=", 1)
            for piece in header.split(",")
            if "=" in piece
        )
        timestamp, signature = parts.get("t"), parts.get("v1")
        if not timestamp or not signature:
            raise WebhookSignatureError("header is not t=...,v1=...")

        try:
            age = abs(utcnow().timestamp() - float(timestamp))
        except ValueError:
            raise WebhookSignatureError("timestamp is not a number") from None

        if age > TOLERANCE_SECONDS:
            raise WebhookSignatureError(
                f"timestamp is {age:.0f}s away, over the "
                f"{TOLERANCE_SECONDS}s tolerance",
            )

        expected = hmac.new(
            self._secret,
            timestamp.encode() + b"." + body,
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected, signature):
            raise WebhookSignatureError("digest does not match")

    def parse(self, body: bytes, headers: Mapping[str, str]) -> Event:
        """Return the verified event a delivery describes.

        Verification first, always: a body that cannot be proved is not
        a body worth parsing.

        Parameters
        ----------
        body : `bytes`
            The raw request body, exactly as it arrived.
        headers : `Mapping[str, str]`
            The request headers, looked up case-insensitively.

        Returns
        -------
        `Event`
            The parsed event.

        Raises
        ------
        `WebhookSignatureError`
            If the delivery cannot be proved to come from Scrydex.
        `WebhookError`
            If the body is not a valid event payload.
        """
        self.verify(body, headers)
        return parse_event(body)

    def _is_duplicate(self, event_id: str) -> bool:
        """Return whether this ID has already been delivered, recording
        it if not."""
        if event_id in self._seen:
            return True

        self._seen.add(event_id)
        self._order.append(event_id)
        if len(self._order) > SEEN_LIMIT:
            self._seen.discard(self._order.popleft())
        return False

    # Serving

    async def serve(self, host: str, port: int) -> None:
        """Listen for deliveries until cancelled.

        Returns only when the task running it is cancelled. Handlers
        still running at that point are given time to finish.

        Parameters
        ----------
        host : `str`
            The address to bind.
        port : `int`
            The port to bind.
        """
        server = await asyncio.start_server(self._handle, host, port)
        bound = ", ".join(
            str(sock.getsockname()) for sock in server.sockets
        )
        LOG.info("listening for Scrydex webhooks on %s%s", bound, self._path)

        try:
            async with server:
                await server.serve_forever()
        finally:
            # Handlers from the last deliveries may still be running, and
            # answering before dispatching is what gives them time to
            # finish.
            if self._tasks:
                LOG.debug("waiting on %d running handler(s)", len(self._tasks))
                await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
    ) -> None:
        """Read one connection's request, answer it, and dispatch any
        event it carried."""
        if len(self._live) >= MAX_CONNECTIONS:
            LOG.warning(
                "closed a webhook connection: %d already being read",
                len(self._live),
            )
            writer.close()
            return

        self._live.add(writer)
        try:
            # The read is bounded; the dispatch below is not: a handler
            # may be slow, and a peer may not.
            async with asyncio.timeout(READ_TIMEOUT):
                status, event = await self._read_request(reader)
            respond(writer, status)
            await writer.drain()

            # After the response is flushed, never before: a handler is
            # allowed to be slow, and a redelivery is what being slow
            # before this line would cost.
            if event is not None:
                task: asyncio.Task[None] = asyncio.create_task(
                    self._dispatch(event),
                )
                self._tasks.add(task)
                discard = self._tasks.discard
                task.add_done_callback(discard)
        except TimeoutError:
            # Unanswered: there is no request to answer, and a peer that
            # sends nothing is owed nothing.
            LOG.debug("a webhook connection did not finish its request in time")
        except (ConnectionError, asyncio.IncompleteReadError):
            # The peer hung up mid-request. Nothing to answer and
            # nothing to fix; a retry will arrive if it mattered.
            LOG.debug("a webhook connection closed before it was answered")
        except Exception:
            LOG.exception("failed to answer a webhook delivery")
        finally:
            self._live.discard(writer)
            writer.close()
            # The response is already drained, so this only waits for
            # the teardown, and a peer that hung up first makes it
            # raise, which is not a failure to answer.
            with suppress(OSError):
                await writer.wait_closed()

    async def _read_request(
        self, reader: asyncio.StreamReader,
    ) -> tuple[int, Event | None]:
        """Return the status to answer with, and the event to dispatch
        if there is one.

        Every refusal returns here rather than raising, because each one
        is a status code the peer is owed and `serve` must keep
        listening whatever a single request turns out to be.

        Returns
        -------
        `tuple[int, Event | None]`
            The status, and the event where one was parsed and had not
            been delivered before.
        """
        request_line = await reader.readuntil(b"\r\n")
        try:
            method, target, _ = request_line.decode("latin-1").split(maxsplit=2)
        except ValueError:
            return 400, None

        headers = await read_headers(reader)
        if headers is None:
            # WARNING, not DEBUG: the same category as the body cap,
            # which is to say something that found the port and
            # misbehaved. No delivery sends this many headers.
            LOG.warning("refused an oversized webhook header block")
            return 431, None

        # Route and method before the body: a probe for /admin should
        # not get to hand this process bytes to buffer. Normalised the
        # same way `WebhookConfig` normalises its path, so a trailing
        # slash is not the difference between a delivery and a 404, and
        # a path of "/" still matches itself.
        route = target.partition("?")[0]
        if (route.rstrip("/") or "/") != self._path:
            LOG.debug("404 for a request to %r", target)
            return 404, None

        if method.upper() != "POST":
            return 405, None

        try:
            length = int(headers.get("content-length", ""))
        except ValueError:
            # Includes a chunked body, which carries no length and which
            # this receiver does not read.
            return 411, None

        if length > MAX_BODY_BYTES:
            LOG.warning("refused a %d byte webhook body", length)
            return 413, None

        body = await reader.readexactly(length)

        try:
            event = self.parse(body, headers)
        except WebhookSignatureError as error:
            # WARNING, not DEBUG: the only thing that reaches here is
            # something that found the port and could not prove itself.
            LOG.warning("rejected a webhook delivery: %s", error.reason)
            return 401, None
        except Exception as error:
            LOG.warning("could not read a webhook delivery: %s", error)
            return 400, None

        if self._is_duplicate(event.id):
            # Answered 200 so Scrydex stops retrying, and handled once.
            LOG.debug("event %s was already delivered", event.id)
            return 200, None

        return 200, event


# HTTP

REASONS = {
    200: "OK",
    400: "Bad Request",
    401: "Unauthorized",
    404: "Not Found",
    405: "Method Not Allowed",
    411: "Length Required",
    413: "Payload Too Large",
    431: "Request Header Fields Too Large",
}


async def read_headers(
    reader: asyncio.StreamReader,
) -> dict[str, str] | None:
    """Return the request headers, lowercased, up to the blank line.

    Lowercased because HTTP header names are case-insensitive and the
    lookups below are not.

    Returns
    -------
    `dict[str, str]` | `None`
        The headers, or `None` where the block ran past either cap,
        which is a 431 and not a header set.
    """
    headers: dict[str, str] = {}
    read = 0

    for _ in range(MAX_HEADER_LINES):
        line = await reader.readuntil(b"\r\n")
        if line in (b"\r\n", b"\n", b""):
            return headers
        read += len(line)
        if read > MAX_HEADER_BYTES:
            return None
        name, _, value = line.decode("latin-1").partition(":")
        headers[name.strip().lower()] = value.strip()

    return None


def respond(writer: asyncio.StreamWriter, status: int) -> None:
    """Write a bodyless response and close the connection."""
    reason = REASONS.get(status, "Error")
    writer.write(
        f"HTTP/1.1 {status} {reason}\r\n"
        f"Content-Length: 0\r\n"
        f"Connection: close\r\n"
        f"\r\n".encode("latin-1"),
    )


def lookup(headers: Mapping[str, str], name: str) -> str | None:
    """Return one header, found whatever case the caller's mapping keeps
    it in.

    `WebhookReceiver.parse` is public and takes any mapping, and not all
    of them lowercase their keys.

    Returns
    -------
    `str` | `None`
        The value, or `None` where the mapping carries no such header.
    """
    value = headers.get(name)
    if value is not None:
        return value
    for key, held in headers.items():
        if key.lower() == name:
            return held
    return None
