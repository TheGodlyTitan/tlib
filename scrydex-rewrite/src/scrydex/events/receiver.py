from __future__ import annotations
from typing import TYPE_CHECKING, Any
from contextlib import suppress
from http import HTTPStatus
import asyncio
import logging

from scrydex.errors import ConfigError, WebhookError, WebhookSignatureError

from .http_request import MAX_HEAD_BYTES, HTTPRequest, RequestRefused
from .parsing import parse_event
from .signature import verify_signature

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping
    from .event import Event


__all__ = (
    "WebhookReceiver",
)


LOG = logging.getLogger(__name__)

READ_TIMEOUT = 10.0
"""Seconds a peer has to send its request."""

MAX_CONNECTIONS = 32
"""Requests read at once. A further connection is closed unanswered, and
Scrydex delivers again."""

SEEN_LIMIT = 1024
"""How many event IDs are remembered, to run a repeated delivery once. They
are lost when the process ends."""


class WebhookReceiver:
    """Proves that deliveries are genuine, answers them and passes them on.

    It serves one route over plain HTTP/1.1, without TLS, chunked bodies or
    connection reuse. Put a web server in front of it where those matter.

    Parameters
    ----------
    secret : `str`
        What Scrydex signs deliveries with.
    path : `str`
        The route deliveries arrive on.
    dispatch : `Callable[[Event], Coroutine[Any, Any, None]]`
        Called with each new event, once it has been answered.

    Raises
    ------
    `ConfigError`
        If the secret is empty, since anyone could sign with that.
    """

    def __init__(
        self,
        secret:   str,
        path:     str,
        dispatch: Callable[[Event], Coroutine[Any, Any, None]],
    ) -> None:
        if not secret:
            raise ConfigError("the webhook secret is empty")
        self._secret   = secret.encode()
        self._path     = path
        self._dispatch = dispatch
        # In the order they arrived, which a `set` does not keep.
        self._seen:     dict[str, None]           = {}
        self._reading:  set[asyncio.StreamWriter] = set()
        # The loop itself holds no more than a weak reference to a task.
        self._handling: set[asyncio.Task[None]]   = set()

    # ── Deliveries ───────────────────────────────────────────────────────────

    def verify(self, body: bytes, headers: Mapping[str, str]) -> None:
        """Raise unless a delivery came from Scrydex.

        Raises
        ------
        `WebhookSignatureError`
            If it cannot be proved.
        """
        verify_signature(self._secret, body, headers)

    def parse(self, body: bytes, headers: Mapping[str, str]) -> Event:
        """Return the event of a delivery that came from Scrydex.

        Raises
        ------
        `WebhookSignatureError`
            If that cannot be proved. The body is then not read.
        `WebhookError`
            If the body is not an event.
        """
        self.verify(body, headers)
        return parse_event(body)

    def _is_new(self, event: Event) -> bool:
        """Return whether an event has not been seen, and remember it."""
        if event.id in self._seen:
            return False
        self._seen[event.id] = None
        if len(self._seen) > SEEN_LIMIT:
            del self._seen[next(iter(self._seen))]
        return True

    # ── Serving ──────────────────────────────────────────────────────────────

    async def serve(self, host: str, port: int) -> None:
        """Listen until cancelled, then wait for the handlers still running."""
        server = await asyncio.start_server(
            self._handle, host, port, limit=MAX_HEAD_BYTES,
        )
        addresses = ", ".join(str(s.getsockname()) for s in server.sockets)
        LOG.info("listening for webhooks on %s at %s", addresses, self._path)
        try:
            async with server:
                await server.serve_forever()
        finally:
            await asyncio.gather(*self._handling, return_exceptions=True)

    async def _handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
    ) -> None:
        """Answer one connection."""
        if len(self._reading) >= MAX_CONNECTIONS:
            LOG.warning("closed a webhook connection: too many at once")
            writer.close()
            return

        self._reading.add(writer)
        try:
            async with asyncio.timeout(READ_TIMEOUT):
                status, event = await self._read(reader)
            try:
                writer.write(response(status))
                await writer.drain()
            finally:
                # Answered first, since a slow answer is delivered again.
                # Also if the peer has gone: the event counts as seen, so
                # the next delivery of it would not run.
                if event is not None:
                    self._start(event)
        except (TimeoutError, OSError, asyncio.IncompleteReadError) as exc:
            LOG.debug("a webhook connection was lost (%s)", type(exc).__name__)
        except Exception:
            LOG.exception("failed to answer a webhook connection")
        finally:
            self._reading.discard(writer)
            writer.close()
            with suppress(OSError):
                await writer.wait_closed()

    async def _read(
        self, reader: asyncio.StreamReader,
    ) -> tuple[HTTPStatus, Event | None]:
        """Return the status to answer with, and the event if it is new."""
        try:
            request = await HTTPRequest.read(reader)
            # Before the body, so only the one route can make it be read.
            if (request.path.rstrip("/") or "/") != self._path:
                raise RequestRefused(HTTPStatus.NOT_FOUND, "another path")
            if request.method.upper() != "POST":
                raise RequestRefused(
                    HTTPStatus.METHOD_NOT_ALLOWED, "not a POST",
                )
            body  = await request.read_body(reader)
            event = self.parse(body, request.headers)
        except RequestRefused as exc:
            LOG.warning("refused a webhook request: %s", exc)
            return exc.status, None
        except WebhookSignatureError as exc:
            LOG.warning("refused a webhook delivery: %s", exc.reason)
            return HTTPStatus.UNAUTHORIZED, None
        except WebhookError as exc:
            LOG.warning("could not read a webhook delivery: %s", exc)
            return HTTPStatus.BAD_REQUEST, None

        if not self._is_new(event):
            LOG.debug("event %s was delivered before", event.id)
            return HTTPStatus.OK, None
        return HTTPStatus.OK, event

    def _start(self, event: Event) -> None:
        """Pass an event on without waiting for it."""
        task = asyncio.create_task(self._run(event))
        self._handling.add(task)
        task.add_done_callback(self._handling.discard)

    async def _run(self, event: Event) -> None:
        try:
            await self._dispatch(event)
        except Exception:
            LOG.exception("could not handle event %s", event.id)


def response(status: HTTPStatus) -> bytes:
    """Return an answer without a body."""
    return (
        f"HTTP/1.1 {status.value} {status.phrase}\r\n"
        "Content-Length: 0\r\n"
        "Connection: close\r\n\r\n"
    ).encode()
