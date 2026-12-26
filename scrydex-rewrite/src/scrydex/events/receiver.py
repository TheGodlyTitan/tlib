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
    from collections.abc import Awaitable, Callable, Coroutine, Mapping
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
        Called with each new event. The answer does not wait for it.
    prepare : `Callable[[Event], Awaitable[None]]` | `None`
        Awaited before a new event is answered. If it raises, the answer is
        a 500 and the event is not remembered, so Scrydex delivers it again.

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
        prepare:  Callable[[Event], Awaitable[None]] | None = None,
    ) -> None:
        if not secret:
            raise ConfigError("the webhook secret is empty")
        self._secret   = secret.encode()
        self._path     = path
        self._dispatch = dispatch
        self._prepare  = prepare
        # In the order they arrived, which a `set` does not keep. `False`
        # until an event is prepared.
        self._seen: dict[str, bool] = {}
        # Connections that may never send anything more.
        self._reading:   set[asyncio.StreamWriter] = set()
        self._answering: set[asyncio.Task[Any]]    = set()
        # The loop itself holds no more than a weak reference to a task.
        self._handling:  set[asyncio.Task[None]]   = set()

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

    async def _accept(self, event: Event) -> tuple[HTTPStatus, bool]:
        """Return the status to answer with, and whether to pass it on."""
        if event.id in self._seen:
            LOG.debug("event %s was delivered before", event.id)
            # The first delivery may still fail, so this one is not taken.
            prepared = self._seen[event.id]
            status   = HTTPStatus.OK if prepared else (
                HTTPStatus.SERVICE_UNAVAILABLE
            )
            return status, False

        self._seen[event.id] = False
        if len(self._seen) > SEEN_LIMIT:
            del self._seen[next(iter(self._seen))]
        try:
            if self._prepare is not None:
                await self._prepare(event)
        except BaseException as exc:
            self._seen.pop(event.id, None)
            if not isinstance(exc, Exception):
                raise
            LOG.exception("could not prepare for event %s", event.id)
            return HTTPStatus.INTERNAL_SERVER_ERROR, False
        if event.id in self._seen:
            self._seen[event.id] = True
        return HTTPStatus.OK, True

    # ── Serving ──────────────────────────────────────────────────────────────

    async def serve(
        self,
        host:  str,
        port:  int,
        ready: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        """Listen until cancelled, then finish what has arrived.

        Deliveries that were read are answered, and their handlers run.

        Parameters
        ----------
        ready
            Awaited once the port is open.

        Raises
        ------
        `OSError`
            If the port cannot be opened.
        """
        server = await asyncio.start_server(
            self._handle, host, port, limit=MAX_HEAD_BYTES,
        )
        addresses = ", ".join(str(s.getsockname()) for s in server.sockets)
        LOG.info("listening for webhooks on %s at %s", addresses, self._path)
        try:
            async with server:
                try:
                    if ready is not None:
                        await ready()
                    # It accepts already. When `serve_forever` is cancelled,
                    # it hangs up on deliveries not answered yet.
                    await asyncio.get_running_loop().create_future()
                finally:
                    # The server waits for its connections, and a silent one
                    # would hold it up.
                    for writer in self._reading:
                        writer.close()
        finally:
            # These come first, as each can start a handler.
            await asyncio.gather(*self._answering, return_exceptions=True)
            await asyncio.gather(*self._handling, return_exceptions=True)

    async def _handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
    ) -> None:
        """Answer one connection."""
        if len(self._answering) >= MAX_CONNECTIONS:
            LOG.warning("closed a webhook connection: too many at once")
            writer.close()
            return

        task = asyncio.current_task()
        assert task is not None
        self._answering.add(task)
        self._reading.add(writer)
        try:
            async with asyncio.timeout(READ_TIMEOUT):
                status, event = await self._read(reader)
            self._reading.discard(writer)
            if event is not None:
                status, is_new = await self._accept(event)
                event          = event if is_new else None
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
            self._answering.discard(task)

    async def _read(
        self, reader: asyncio.StreamReader,
    ) -> tuple[HTTPStatus, Event | None]:
        """Return a request's event, or the status to refuse it with."""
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
            # Scanners find any public port, but only a delivery is too big.
            LOG.log(
                logging.WARNING
                if exc.status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
                else logging.DEBUG,
                "refused a webhook request: %s",
                exc,
            )
            return exc.status, None
        except WebhookSignatureError as exc:
            LOG.warning("refused a webhook delivery: %s", exc.reason)
            return HTTPStatus.UNAUTHORIZED, None
        except WebhookError as exc:
            LOG.warning("could not read a webhook delivery: %s", exc)
            return HTTPStatus.BAD_REQUEST, None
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
