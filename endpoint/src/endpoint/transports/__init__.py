"""Holds the transport contract and its HTTPX implementations.

A transport sends one resolved `Request` and returns one `Response`. It
owns connection pooling, proxies and TLS, and nothing above them: it
never builds a URL, reads a declaration, follows a redirect, or decodes
a body.

A transport may also have a ``stream`` method taking a request and
returning a `Stream` or `AsyncStream`. It is optional, and only an
operation returning a stream asks for it.

Two protocols rather than one, because a blocking call and an awaitable
call are not interchangeable. `httpx2` supplies both clients, so both
implementations are thin.
"""
from .transport import SyncTransport
from .async_transport import AsyncTransport
from .httpx import HTTPXTransport
from .async_httpx import AsyncHTTPXTransport
from .checks import (
    require_async,
    require_sync,
    sends_coroutine,
)
from .uploads import (
    read_upload_async,
    read_upload,
)
from .sendable import check_sendable


__all__ = (
    "AsyncHTTPXTransport",
    "AsyncTransport",
    "HTTPXTransport",
    "SyncTransport",
    "read_upload_async",
    "sends_coroutine",
    "check_sendable",
    "require_async",
    "read_upload",
    "require_sync",
)
