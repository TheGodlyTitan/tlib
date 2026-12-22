"""Refuses a transport of the wrong execution mode."""
from __future__ import annotations
from inspect import iscoroutinefunction

from endpoint.errors import ConfigurationError

from .transport import SyncTransport
from .async_transport import AsyncTransport


__all__ = (
    "sends_coroutine",
    "require_async",
    "require_sync",
)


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
