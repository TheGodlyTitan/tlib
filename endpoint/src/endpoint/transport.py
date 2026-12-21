"""Holds the transport contract and its HTTPX implementations.

A transport sends one resolved `Request` and returns one `Response`. It
owns connection pooling, redirects, proxies and TLS, and nothing above
them: it never builds a URL, reads a declaration, or decodes a body.

A transport may also have a ``stream`` method taking a request and
returning a `Stream` or `AsyncStream`. It is optional, and only an
operation returning a stream asks for it.

Two protocols rather than one, because a blocking call and an awaitable
call are not interchangeable. `httpx` supplies both clients, so both
implementations are thin.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol
from urllib.parse import urlencode, quote
from inspect import iscoroutinefunction
from contextlib import contextmanager

from .errors import (
    RequestValidationError,
    EndpointTimeoutError,
    ConfigurationError,
    TransportError,
)
from .streaming import (
    AsyncStream,
    Stream,
)
from .response import Response

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator
    from types import TracebackType
    from typing import Any
    import httpx
    from .request import Request


__all__ = (
    "AsyncHTTPXTransport",
    "translate_errors",
    "sends_coroutine",
    "AsyncTransport",
    "HTTPXTransport",
    "build_response",
    "SyncTransport",
    "require_async",
    "complete_url",
    "require_sync",
    "send_kwargs",
    "build_head",
)


@runtime_checkable
class SyncTransport(Protocol):
    """Sends a request and blocks until the response arrives."""

    def send(self, request: Request) -> Response:
        """Return the response to `request`.

        Raises
        ------
        `TransportError`
            If the request could not be delivered or no response
            arrived.
        """
        ...

    def close(self) -> None:
        """Release every connection this transport holds."""
        ...


@runtime_checkable
class AsyncTransport(Protocol):
    """Sends a request and awaits the response."""

    async def send(self, request: Request) -> Response:
        """Return the response to `request`.

        Raises
        ------
        `TransportError`
            If the request could not be delivered or no response
            arrived.
        """
        ...

    async def close(self) -> None:
        """Release every connection this transport holds."""
        ...


def build_response(raw: httpx.Response, request: Request) -> Response:
    """Return one framework response built from an HTTPX response."""
    return Response(
        status_code = raw.status_code,
        headers     = {k.lower(): v for k, v in raw.headers.items()},
        content     = raw.content,
        request     = request,
        raw         = raw,
        elapsed     = raw.elapsed.total_seconds() if raw.is_closed else None,
    )


def build_head(raw: httpx.Response, request: Request) -> Response:
    """Return the framework response of a stream, its body unread."""
    return Response(
        status_code = raw.status_code,
        headers     = {k.lower(): v for k, v in raw.headers.items()},
        request     = request,
        raw         = raw,
    )


@contextmanager
def translate_errors(request: Request) -> Iterator[None]:
    """Raise the framework's own error for any HTTPX raises inside.

    Raises
    ------
    `EndpointTimeoutError`
        If a network operation timed out.
    `TransportError`
        If the request failed in any other way.
    `RequestValidationError`
        If the URL cannot be sent at all.
    """
    import httpx

    try:
        yield
    except httpx.TimeoutException as exc:
        raise EndpointTimeoutError(f"{request} timed out") from exc
    except httpx.HTTPError as exc:
        raise TransportError(f"{request} failed: {exc}") from exc
    except httpx.InvalidURL as exc:
        raise RequestValidationError(f"{request} is not sendable: {exc}") from exc


def complete_url(request: Request) -> str:
    """Return the request's URL with its parameters encoded into it.

    Encoded here because HTTPX releases disagree on a value that already
    holds a percent sign, and some send it as a different value.
    """
    if not request.params:
        return request.url
    url    = request.url.partition("#")[0]
    joiner = "&" if "?" in url else "?"
    query  = urlencode(request.params, quote_via=quote)
    return f"{url}{joiner}{query}"


def send_kwargs(request: Request) -> dict[str, Any]:
    """Return the keyword arguments one request becomes for HTTPX."""
    kwargs: dict[str, Any] = {
        "method":  request.method,
        "url":     complete_url(request),
        "headers": dict(request.headers),
    }

    if request.content is not None:
        kwargs["content"] = request.content
    if request.files is not None:
        kwargs["files"] = dict(request.files)
    if request.timeout is not None:
        kwargs["timeout"] = request.timeout

    return kwargs


class HTTPXTransport:
    """Sends requests through a blocking ``httpx.Client``.

    Parameters
    ----------
    client
        An externally managed client to use instead of a new one. The
        transport does not close a client it was given, since whoever
        created it owns its lifetime.
    """

    def __init__(
        self,
        client:  httpx.Client | None = None,
        timeout: float               = 30.0,
        **options: Any,
    ) -> None:
        import httpx

        self.owns_client = client is None
        self.client      = client or httpx.Client(timeout=timeout, **options)

    def send(self, request: Request) -> Response:
        """Return the response to `request`."""
        with translate_errors(request):
            raw = self.client.request(**send_kwargs(request))
        return build_response(raw, request)

    def stream(self, request: Request) -> Stream:
        """Return the response to `request` with its body unread."""
        with translate_errors(request):
            built = self.client.build_request(**send_kwargs(request))
            raw   = self.client.send(built, stream=True)

        def chunks() -> Iterator[bytes]:
            with translate_errors(request):
                yield from raw.iter_bytes()

        return Stream(build_head(raw, request), chunks(), raw.close)

    def close(self) -> None:
        """Close the client, unless it was supplied from outside."""
        if self.owns_client:
            self.client.close()

    def __enter__(self) -> HTTPXTransport:
        return self

    def __exit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


class AsyncHTTPXTransport:
    """Sends requests through an ``httpx.AsyncClient``.

    Parameters
    ----------
    client
        An externally managed client to use instead of a new one. The
        transport does not close a client it was given.
    """

    def __init__(
        self,
        client:  httpx.AsyncClient | None = None,
        timeout: float                    = 30.0,
        **options: Any,
    ) -> None:
        import httpx

        self.owns_client = client is None
        self.client      = client or httpx.AsyncClient(
            timeout = timeout,
            **options,
        )

    async def send(self, request: Request) -> Response:
        """Return the response to `request`."""
        with translate_errors(request):
            raw = await self.client.request(**send_kwargs(request))
        return build_response(raw, request)

    async def stream(self, request: Request) -> AsyncStream:
        """Return the response to `request` with its body unread."""
        with translate_errors(request):
            built = self.client.build_request(**send_kwargs(request))
            raw   = await self.client.send(built, stream=True)

        async def chunks() -> AsyncIterator[bytes]:
            with translate_errors(request):
                async for chunk in raw.aiter_bytes():
                    yield chunk

        return AsyncStream(build_head(raw, request), chunks(), raw.aclose)

    async def close(self) -> None:
        """Close the client, unless it was supplied from outside."""
        if self.owns_client:
            await self.client.aclose()

    async def __aenter__(self) -> AsyncHTTPXTransport:
        return self

    async def __aexit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()


def sends_coroutine(transport: object) -> bool:
    """Return whether `transport.send` must be awaited.

    `runtime_checkable` compares method names alone, so it cannot tell
    the two transport protocols apart -- both declare `send` and
    `close`. The awaitability of `send` is what actually separates them.
    """
    send = getattr(transport, "send", None)
    if send is None:
        return False
    return iscoroutinefunction(send)


def require_sync(transport: object) -> SyncTransport:
    """Return `transport` if it can serve a blocking client.

    Raises
    ------
    `ConfigurationError`
        If the object has no `send`, or if its `send` is a coroutine
        function, which means an async transport reached a blocking
        client.
    """
    if not isinstance(transport, SyncTransport):
        raise ConfigurationError(
            f"{type(transport).__name__} declares no send() and close(); a "
            f"blocking client needs a transport satisfying SyncTransport",
        )
    if sends_coroutine(transport):
        raise ConfigurationError(
            f"{type(transport).__name__}.send() is a coroutine function; a "
            f"blocking client cannot await it. Use Client with "
            f"HTTPXTransport, or AsyncClient with this transport",
        )
    return transport


def require_async(transport: object) -> AsyncTransport:
    """Return `transport` if it can serve an awaitable client.

    Raises
    ------
    `ConfigurationError`
        If the object has no `send`, or if its `send` is not a coroutine
        function, which means a blocking transport reached an async
        client.
    """
    if not isinstance(transport, AsyncTransport):
        raise ConfigurationError(
            f"{type(transport).__name__} declares no send() and close(); an "
            f"async client needs a transport satisfying AsyncTransport",
        )
    if not sends_coroutine(transport):
        raise ConfigurationError(
            f"{type(transport).__name__}.send() is not a coroutine function; "
            f"an async client has nothing to await. Use AsyncClient with "
            f"AsyncHTTPXTransport, or Client with this transport",
        )
    return transport
