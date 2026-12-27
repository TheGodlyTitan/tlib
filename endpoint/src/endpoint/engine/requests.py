from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urljoin
from uuid import uuid4

from endpoint.errors import RequestValidationError
from endpoint.messages import (
    hide_credentials,
    IDEMPOTENT_METHODS,
    RequestOptions,
    merge_headers,
    read_iterators,
    encode_params,
    encode_query,
    is_complete,
    name_text,
    JSON_MEDIA,
    QueryStyle,
    HTTPMethod,
    Headers,
    Request,
)

from .call import (
    accepts_any_2xx,
    Call,
)
from .bodies import encode_body
from .responses import (
    check_response,
    is_stream,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence, Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from .runtime import Runtime


__all__ = (
    "resolve_headers",
    "resolve_params",
    "direct_call",
    "follow_call",
    "resolve_key",
    "build_call",
)


def build_call(
    runtime:   Runtime,
    method:    str,
    url:       str,
    query:     Sequence[tuple[str, str]]   = (),
    headers:   Mapping[str, str | None]    = {},
    body:      object                      = None,
    media:     str                         = JSON_MEDIA,
    options:   RequestOptions | None       = None,
    accepts:   Callable[[int], bool]       = accepts_any_2xx,
    signed:    bool                        = True,
    retry:     bool | None                 = None,
    is_stream: bool                        = False,
    defaults:  bool                        = True,
    errors:    Mapping[int, ErrorRule] | None = None,
) -> Call:
    """Return a call for an absolute URL, client configuration applied.

    A query parameter or header named here replaces the client's default
    of the same name instead of being sent beside it, and one in `options`
    replaces both. A `None` there or in `headers` leaves out the one it
    names. An idempotency key
    is the one in `options`, then one already among the headers, then a
    generated one where the method needs it. A ``Content-Type`` that names no
    boundary is left out of a multipart call, as the transport writes it.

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
        If an idempotency key is empty, or is given and the client declares
        no header to carry it, a header's value is not text, or a parameter in
        `options` has no text form or is an iterator added after the options
        were made.
    """
    options = options or RequestOptions()

    content, files = encode_body(runtime, body, media)

    typed: dict[str, str | None] = {}
    if files is not None:
        # The transport writes it, with the boundary the body needs.
        typed = {"Content-Type": None}
    elif content is not None:
        typed = {"Content-Type": media}
    merged = resolve_headers(runtime, typed, media, headers, options)
    label  = Headers(merged).get("Content-Type") if files else None
    # One that is not text is left for `Request` to refuse.
    if isinstance(label, str) and not names_boundary(label):
        merged = merge_headers(merged, {"Content-Type": None})

    key = resolve_key(runtime, method, merged, options)
    if key is not None and runtime.idempotency_header is not None:
        merged = merge_headers(merged, {runtime.idempotency_header: key})

    params   = resolve_params(runtime, query, options, defaults)
    timeout  = options.timeout
    deadline = options.deadline

    return Call(
        request = Request(
            method          = method,
            url             = url,
            params          = params,
            headers         = merged,
            content         = content,
            files           = files,
            timeout         = runtime.timeout if timeout is ... else timeout,
            idempotency_key = key,
        ),
        accepts   = accepts,
        signed    = signed,
        retry     = retry,
        deadline  = runtime.deadline if deadline is ... else deadline,
        is_stream = is_stream,
        errors    = runtime.errors if errors is None else errors,
    )


def resolve_headers(
    runtime: Runtime,
    typed:   Mapping[str, str | None],
    media:   str,
    headers: Mapping[str, str | None],
    options: RequestOptions,
) -> dict[str, str]:
    """Return a call's headers, each from the source that wins it.

    `options` wins over `headers`, and `headers` over the client's own. The
    ``Content-Type`` in `typed` wins over the client's unless `media` is
    `JSON_MEDIA`, as a client may name its own kind of JSON.
    """
    if media == JSON_MEDIA:
        merged = merge_headers(typed, runtime.headers)
    else:
        merged = merge_headers(runtime.headers, typed)
    # Most calls name none, and merging nothing still reads every header.
    for named in (headers, options.headers):
        if type(named) is not dict or named:
            merged = merge_headers(merged, named)
    return merged


def resolve_key(
    runtime: Runtime,
    method:  str,
    headers: Mapping[str, str],
    options: RequestOptions,
) -> str | None:
    """Return a call's idempotency key, or `None` where it has none.

    The one in `options` wins, then the one `headers` holds. One is
    generated where a method that needs it was given neither.

    Raises
    ------
    `RequestValidationError`
        If the key is empty, or is given in `options` and the client
        declares no header to carry it.
    """
    key = options.idempotency_key
    if runtime.idempotency_header is None:
        if key is not None:
            raise RequestValidationError(
                "an idempotency key was given, but this client declares no "
                "IDEMPOTENCY_HEADER to send it in",
            )
        return None

    if key is None:
        key = Headers(headers).get(runtime.idempotency_header)
    if key is None and method.upper() not in IDEMPOTENT_METHODS:
        key = uuid4().hex
    if key == "":
        raise RequestValidationError(
            f"the idempotency key in {runtime.idempotency_header} is "
            f"empty, so no API could recognise a repeat; give one, or "
            f"None",
        )
    return key


def resolve_params(
    runtime:  Runtime,
    query:    Sequence[tuple[str, str]],
    options:  RequestOptions,
    defaults: bool,
) -> tuple[tuple[str, str | bytes], ...]:
    """Return a call's query parameters, each from the source that wins it.

    `options` wins over `query`, and `query` over the client's defaults.

    Parameters
    ----------
    defaults
        Whether to add the client's defaults at all.

    Raises
    ------
    `RequestValidationError`
        If a parameter in `options` has no text form, or is an iterator
        added after the options were made.
    """
    named = {name for name, _ in query}
    base  = [
        pair for pair in runtime.query_params
        if defaults and pair[0] not in named
    ]
    # Made options hold none, so this one was added to them afterwards.
    held = dict(options.params.items())
    if read_iterators(held) is not held:
        raise RequestValidationError(
            "options.params holds an iterator, which can be sent only once; "
            "give a list",
        )
    extra    = encode_params(options.params)
    replaced = {name_text(name) for name in options.params}
    declared = [pair for pair in (*base, *query) if pair[0] not in replaced]
    return (*declared, *extra)


def names_boundary(label: str) -> bool:
    """Return whether a ``Content-Type`` names the boundary of its parts.

    Read as HTTPX reads it, which else writes the parts with a boundary of
    its own.
    """
    kind, *settings = label.split(";")
    pairs = (setting.strip().partition("=") for setting in settings)
    named = [value for name, _, value in pairs if name.lower() == "boundary"]
    return (
        kind.startswith("multipart/form-data")
        and bool(named and named[0].strip('"'))
    )


def direct_call(
    runtime:  Runtime,
    method:   str,
    url:      str,
    response: Any,
    params:   Mapping[str, object] | None,
    headers:  Mapping[str, str | None] | None,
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

    Raises
    ------
    `DefinitionError`
        If `response` is a bare `Result`, or one around a stream.
    """
    check_response(response)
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

    Parameters
    ----------
    url
        A complete URL, or one relative to the client's host.

    Raises
    ------
    `DefinitionError`
        If `response` is a bare `Result`, or one around a stream.
    `RequestValidationError`
        If `url` is not a URL.
    """
    check_response(response)
    if not is_complete(url):
        try:
            url = urljoin(f"{runtime.base_url}/", url)
        except ValueError:
            raise RequestValidationError(
                f"{hide_credentials(url)} is not a valid URL",
            ) from None
    is_own = runtime.is_own_origin(url)
    call   = build_call(
        runtime,
        HTTPMethod.GET,
        url,
        signed    = is_own,
        is_stream = is_stream(response),
        defaults  = False,
    )
    return call if is_own else call.without_credentials()
