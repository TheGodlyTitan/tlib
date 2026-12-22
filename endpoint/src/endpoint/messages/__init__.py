"""Holds what is sent and received, and how values become text.

Requests, responses and streams are what a transport exchanges. Path
templates belong here too: clients need them, and mounts need clients.
"""
from .method import (
    IDEMPOTENT_METHODS,
    OpMethod,
)
from .media import (
    JSON_MEDIA,
    bare_media,
)
from .query import (
    flatten_pairs,
    encode_query,
    query_scalar,
    QueryStyle,
)
from .segments import (
    encode_segment,
    check_fixed,
)
from .template import PathTemplate
from .origins import (
    CREDENTIAL_HEADERS,
    hide_credentials,
    same_origin,
)
from .headers import (
    merge_headers,
    Headers,
)
from .request import Request
from .options import RequestOptions
from .response import (
    read_http_date,
    Response,
)
from .result import Result
from .stream import Stream
from .async_stream import AsyncStream


__all__ = (
    "CREDENTIAL_HEADERS",
    "read_http_date",
    "IDEMPOTENT_METHODS",
    "hide_credentials",
    "RequestOptions",
    "encode_segment",
    "flatten_pairs",
    "merge_headers",
    "PathTemplate",
    "encode_query",
    "query_scalar",
    "AsyncStream",
    "check_fixed",
    "same_origin",
    "JSON_MEDIA",
    "QueryStyle",
    "bare_media",
    "OpMethod",
    "Response",
    "Headers",
    "Request",
    "Result",
    "Stream",
)
