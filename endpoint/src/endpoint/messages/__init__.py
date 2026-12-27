"""Holds what is sent and received, and how values become text.

Requests, responses and streams are what a transport exchanges. Path
templates belong here too: clients need them, and mounts need clients.
"""
from .method import (
    IDEMPOTENT_METHODS,
    HTTPMethod,
)
from .media import (
    read_charset,
    JSON_MEDIA,
    bare_media,
)
from .text import decode_text
from .query import (
    is_collection,
    flatten_pairs,
    render_named,
    encode_params,
    encode_query,
    query_scalar,
    name_text,
    key_text,
    read_iterators,
    QueryStyle,
)
from .segments import (
    encode_segment,
    same_segment,
    check_fixed,
)
from .template import (
    PathTemplate,
    ROOT_PATH,
)
from .addresses import (
    fill_address,
    is_complete,
    is_sendable,
    check_host,
)
from .origins import (
    CREDENTIAL_HEADERS,
    check_late_password,
    hide_credentials,
    LATE_PASSWORD,
    same_origin,
)
from .headers import (
    merge_headers,
    Headers,
)
from .request import (
    headers_without,
    Request,
)
from .options import (
    RequestOptions,
    read_seconds,
    show_seconds,
)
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
    "check_late_password",
    "IDEMPOTENT_METHODS",
    "hide_credentials",
    "headers_without",
    "RequestOptions",
    "read_seconds",
    "show_seconds",
    "encode_segment",
    "is_collection",
    "flatten_pairs",
    "merge_headers",
    "PathTemplate",
    "encode_params",
    "encode_query",
    "fill_address",
    "query_scalar",
    "read_iterators",
    "read_charset",
    "render_named",
    "same_segment",
    "AsyncStream",
    "check_fixed",
    "LATE_PASSWORD",
    "decode_text",
    "is_complete",
    "is_sendable",
    "check_host",
    "name_text",
    "same_origin",
    "JSON_MEDIA",
    "QueryStyle",
    "bare_media",
    "HTTPMethod",
    "ROOT_PATH",
    "Response",
    "key_text",
    "Headers",
    "Request",
    "Result",
    "Stream",
)
