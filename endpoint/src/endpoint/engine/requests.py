from __future__ import annotations
from typing import TYPE_CHECKING
from uuid import uuid4

from endpoint.errors import RequestValidationError
from endpoint.messages import (
    IDEMPOTENT_METHODS,
    RequestOptions,
    merge_headers,
    encode_query,
    JSON_MEDIA,
    QueryStyle,
    OpMethod,
    Request,
)

from .call import (
    accepts_any_2xx,
    Call,
)
from .bodies import encode_body
from .responses import is_stream

if TYPE_CHECKING:
    from collections.abc import Sequence, Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from .runtime import Runtime


__all__ = (
    "direct_call",
    "follow_call",
    "build_call",
)


def build_call(
    runtime:   Runtime,
    method:    str,
    url:       str,
    query:     Sequence[tuple[str, str]]   = (),
    headers:   Mapping[str, str]           = {},
    body:      object                      = None,
    media:     str                         = JSON_MEDIA,
    options:   RequestOptions | None       = None,
    accepts:   Any                         = accepts_any_2xx,
    signed:    bool                        = True,
    retry:     bool | None                 = None,
    is_stream: bool                        = False,
    defaults:  bool                        = True,
    errors:    Mapping[int, ErrorRule] | None = None,
) -> Call:
    """Return a call for an absolute URL, client configuration applied.

    A query parameter or header named here replaces the client's default
    of the same name instead of being sent beside it.

    Parameters
    ----------
    defaults
        Whether to add the client's default query parameters. False sends
        a URL an API supplied exactly as it was given.
    errors
        The rules naming the exception for each status. `None` uses the
        client's own.

    Raises
    ------
    `RequestValidationError`
        If an idempotency key is given and the client declares no header
        to carry it.
    """
    options = options or RequestOptions()
    merged  = merge_headers(runtime.headers, headers)

    content, files = encode_body(runtime, body, media)
    if content is not None:
        merged = merge_headers({"Content-Type": media}, merged)
    merged = merge_headers(merged, options.headers)

    key = options.idempotency_key
    if runtime.idempotency_header is not None:
        if key is None and method.upper() not in IDEMPOTENT_METHODS:
            key = uuid4().hex
        if key is not None:
            merged = merge_headers(merged, {runtime.idempotency_header: key})
    elif key is not None:
        raise RequestValidationError(
            "an idempotency key was given, but this client declares no "
            "IDEMPOTENCY_HEADER to send it in",
        )

    named = {name for name, _ in query}
    base  = [
        pair for pair in runtime.query_params
        if defaults and pair[0] not in named
    ]
    timeout  = options.timeout if options.timeout is not None else (
        runtime.timeout
    )
    deadline = options.deadline if options.deadline is not None else (
        runtime.deadline
    )

    return Call(
        request = Request(
            method          = method,
            url             = url,
            params          = (*base, *query),
            headers         = merged,
            content         = content,
            files           = files,
            timeout         = timeout,
            idempotency_key = key,
        ),
        accepts   = accepts,
        signed    = signed,
        retry     = retry,
        deadline  = deadline,
        is_stream = is_stream,
        errors    = runtime.errors if errors is None else errors,
    )


def direct_call(
    runtime:  Runtime,
    method:   str,
    url:      str,
    response: Any,
    params:   Mapping[str, object] | None,
    headers:  Mapping[str, str] | None,
    body:     object,
    media:    str,
    options:  RequestOptions | None,
    signed:   bool,
    errors:   Mapping[int, ErrorRule] | None = None,
) -> Call:
    """Return the call one imperative request makes.

    Parameters
    ----------
    params
        Query parameters. A `None` value is omitted.
    signed
        Whether to send credentials where the URL is the client's own.
        A URL pointing elsewhere is never signed, and its query is left
        alone, since either would break or leak through a signed URL.
    """
    query = [
        pair for name, value in (params or {}).items() if value is not None
        for pair in encode_query(name, value, QueryStyle.REPEAT)
    ]
    is_own = runtime.is_own_origin(url)
    call   = build_call(
        runtime,
        method.upper(),
        url,
        query     = query,
        headers   = headers or {},
        body      = body,
        media     = media,
        options   = options,
        signed    = signed and is_own,
        is_stream = is_stream(response),
        defaults  = is_own,
        errors    = errors,
    )
    return call if is_own else call.without_credentials()


def follow_call(runtime: Runtime, url: str, response: Any) -> Call:
    """Return the GET for one URL an API supplied.

    The URL is sent as given: its query is neither reordered nor added
    to, so a signed or filtered link survives intact. Credentials are
    attached only when it is on the client's own origin, because a
    response body is data and may name any host it likes.
    """
    is_own = runtime.is_own_origin(url)
    call   = build_call(
        runtime,
        OpMethod.GET,
        url,
        signed    = is_own,
        is_stream = is_stream(response),
        defaults  = False,
    )
    return call if is_own else call.without_credentials()
