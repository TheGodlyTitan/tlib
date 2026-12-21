"""Holds the transports and assertions an SDK tests against.

A mock transport answers from fixtures and records every request it was
given, so a test can assert what the framework built without a network
call, a key, or a running server.

`from_manifest` reads the operation index a reference API ships and
builds a transport serving all of it at once. ``examples/minecraft``
carries one such manifest.
"""
from .recorded_call import RecordedCall
from .route import Route
from .chunks import (
    CHUNK_SIZE,
    chunk_body,
)
from .router import MockRouter
from .transport import MockTransport
from .async_transport import AsyncMockTransport
from .manifest import from_manifest


__all__ = (
    "AsyncMockTransport",
    "MockTransport",
    "from_manifest",
    "RecordedCall",
    "CHUNK_SIZE",
    "MockRouter",
    "chunk_body",
    "Route",
)
