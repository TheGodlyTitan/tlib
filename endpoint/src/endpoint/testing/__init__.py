"""Holds the transports and assertions an SDK tests against.

A mock transport answers from fixtures and records every request it was
given, so a test can assert what the framework built without a network
call, a key, or a running server.

`from_manifest` reads the operation index a reference API ships and
builds a transport serving all of it at once. ``examples/minecraft``
carries one such manifest.

`uncalled_operations` names the declarations a test has not reached yet,
and `check_operations` raises for one that is broken.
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
from .operation_info import OperationInfo
from .inventory import (
    uncalled_operations,
    list_operations,
)
from .definitions import check_operations


__all__ = (
    "uncalled_operations",
    "AsyncMockTransport",
    "check_operations",
    "list_operations",
    "OperationInfo",
    "MockTransport",
    "from_manifest",
    "RecordedCall",
    "CHUNK_SIZE",
    "MockRouter",
    "chunk_body",
    "Route",
)
