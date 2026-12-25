"""Refuses a transport of the wrong execution mode."""
from __future__ import annotations
from typing import TYPE_CHECKING
from inspect import (
    iscoroutinefunction,
    getattr_static,
    isfunction,
    signature,
)
import sys

from endpoint.errors import ConfigurationError

from .transport import SyncTransport
from .async_transport import AsyncTransport

if sys.version_info >= (3, 14):
    from annotationlib import Format

if TYPE_CHECKING:
    from collections.abc import Callable
    from inspect import Signature
    from typing import Any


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


def read_signature(
    fn:             Callable[..., Any],
    follow_wrapped: bool = True,
) -> Signature:
    """Return what `fn` takes, without evaluating an annotation."""
    # Python 3.14 evaluates them here, and one may be imported only for typing.
    if sys.version_info >= (3, 14):
        return signature(
            fn, follow_wrapped=follow_wrapped, annotation_format=Format.STRING,
        )
    return signature(fn, follow_wrapped=follow_wrapped)


def refuse_bare_class(transport: object) -> None:
    """Raise if `transport` is a class whose `send` needs an instance.

    A class whose `send` takes a request as it is, a static or class
    method, serves as a transport and passes.

    Raises
    ------
    `ConfigurationError`
        If `send` cannot be called with a request alone.
    """
    send = getattr(transport, "send", None)
    # With no `send`, it is left to the checks after.
    if not isinstance(transport, type) or not callable(send):
        return
    plain = getattr_static(transport, "send", None)
    try:
        names = (
            list(read_signature(plain).parameters) if isfunction(plain) else []
        )
    except (TypeError, ValueError):
        # A wrapper of something with no signature is read on its own.
        names = []
    try:
        # A decorator's `*args` hides `self`, so look beneath it. Only where
        # `self` is named: a decorator may supply any other argument.
        shape = read_signature(send, follow_wrapped=names[:1] == ["self"])
    except (TypeError, ValueError):
        # One that does not say what it takes is not refused.
        return
    try:
        shape.bind(None)
    except TypeError:
        raise ConfigurationError(
            f"{transport.__name__} is a class; pass an instance of it",
        ) from None


def require_sync(transport: object) -> SyncTransport:
    """Return `transport` if it can serve a blocking client.

    Raises
    ------
    `ConfigurationError`
        If the object has no `send`, or if its `send` is a coroutine
        function, which means an async transport reached a blocking
        client. Also for a class passed in place of an instance.
    """
    refuse_bare_class(transport)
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
        client. Also for a class passed in place of an instance.
    """
    refuse_bare_class(transport)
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
