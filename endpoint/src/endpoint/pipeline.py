"""Holds request construction and response processing, both mode-free.

Everything between "a caller supplied arguments" and "the engine has a
call to make", and between "a reply arrived" and "the caller has a
result", lives here. None of it blocks and none of it awaits, so both
execution modes share all of it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, get_origin, get_args
from dataclasses import dataclass
from datetime import date, time
from uuid import uuid4
from enum import Enum
import json

from .errors import (
    RequestValidationError,
    ResponseDecodingError,
    ConfigurationError,
    response_error,
)
from .params import (
    encode_query,
    query_scalar,
    JSON_MEDIA,
    bare_media,
    Location,
    Query,
)
from .adapters import ModelConverter
from .codecs import find_codec
from .streaming import (
    AsyncStream,
    Stream,
)
from .execution import Call
from .request import (
    IDEMPOTENT_METHODS,
    RequestOptions,
    merge_headers,
    Request,
)
from .response import (
    Response,
    Result,
)
from .paths import encode_segment

if TYPE_CHECKING:
    from collections.abc import Sequence, Mapping
    from typing import Any
    from .errors import ErrorRule
    from .binding import (
        ArgumentSpec,
        BindingPlan,
    )
    from .paths import PathTemplate
    from .execution import Reply
    from .runtime import Runtime


__all__ = (
    "UNLABELLED_MEDIA",
    "check_media_type",
    "process_response",
    "accepts_any_2xx",
    "encode_argument",
    "decode_result",
    "RequestPlan",
    "check_fixed",
    "decode_body",
    "encode_body",
    "encode_part",
    "to_builtins",
    "build_call",
    "is_stream",
    "plan_call",
)


UNLABELLED_MEDIA = "application/octet-stream"
"""The media type servers send when they do not know a better one."""


@dataclass(frozen=True, slots=True)
class RequestPlan:
    """One operation's resolved declaration, ready to serve calls.

    Built on first use of an operation at a given mount point, when the
    component's prefix is finally known, and reused for every later call
    through that mount.

    Attributes
    ----------
    path : `PathTemplate`
        The operation's own path joined beneath its component's mount
        path. Path-parameter inference reads this, which is why it
        cannot be resolved while the class is still being defined.
    status : `int` | `None`
        The status the operation treats as success. `None` accepts any
        2xx.
    host : `str` | `None`
        The host a component declared for itself. `None` uses the
        client's.
    """

    method:     str
    path:       PathTemplate
    binding:    BindingPlan
    response:   Any
    status:     int | None
    errors:     Mapping[int, ErrorRule]
    auth:       bool
    media_type: str | None
    retry:      bool | None
    host:       str | None

    def accepts(self, status_code: int) -> bool:
        """Return whether `status_code` is this operation's success case."""
        if self.status is not None:
            return status_code == self.status
        return accepts_any_2xx(status_code)


def accepts_any_2xx(status_code: int) -> bool:
    """Return whether a status is in the success range."""
    return 200 <= status_code < 300


def is_stream(model: Any) -> bool:
    """Return whether a declared response asks for an open body."""
    return model is Stream or model is AsyncStream


# ── Requests ─────────────────────────────────────────────────────────────────

def plan_call(
    plan:    RequestPlan,
    runtime: Runtime,
    bound:   Mapping[str, object],
    fixed:   frozenset[str],
    args:    Sequence[object],
    kwargs:  Mapping[str, object],
) -> Call:
    """Return the call one operation's arguments resolve to.

    Values from `bound` fill path placeholders the call did not supply,
    which is how a component bound with `.bind()` feeds its children.

    Parameters
    ----------
    fixed
        Names in `bound` set by a mount, which a call may not change.

    Raises
    ------
    `RequestValidationError`
        If the arguments do not satisfy the declaration, contradict a
        mount, or leave a path placeholder without a value.
    """
    supplied = plan.binding.arguments(args, kwargs, bound)

    path_values: dict[str, object]     = dict(bound)
    query:       list[tuple[str, str]] = []
    headers:     dict[str, str]        = {}
    body:        object                = None
    media                              = JSON_MEDIA

    for spec in plan.binding.specs:
        if spec.name not in supplied:
            continue
        value  = supplied[spec.name]
        marker = spec.marker

        match spec.location:
            case Location.PATH:
                if spec.wire in fixed:
                    check_fixed(spec.wire, bound[spec.wire], value)
                if value is not None and marker.encoder is not None:
                    value = marker.encoder(value)
                path_values[spec.wire] = value
            case Location.QUERY:
                query.extend(encode_argument(runtime, spec, value))
            case Location.HEADER:
                if value is not None:
                    headers[spec.wire] = marker.render(value)
            case Location.BODY:
                body  = value
                media = getattr(marker, "media_type", media)

    missing = sorted(
        name for name in plan.path.params if path_values.get(name) is None
    )
    if missing:
        listed = ", ".join(missing)
        raise RequestValidationError(
            f"{plan.method} {plan.path.template} is missing a value for "
            f"{listed}; supply it as an argument or with .bind()",
        )

    options = supplied.get(plan.binding.options or "")
    if options is not None and not isinstance(options, RequestOptions):
        raise RequestValidationError(
            f"argument {plan.binding.options!r} must be a RequestOptions, "
            f"got {type(options).__name__}",
        )

    if plan.media_type is not None:
        headers = merge_headers({"Accept": plan.media_type}, headers)

    return build_call(
        runtime,
        plan.method,
        f"{plan.host or runtime.base_url}{plan.path.render(path_values)}",
        query     = query,
        headers   = headers,
        body      = body,
        media     = media,
        options   = options,
        accepts   = plan.accepts,
        signed    = plan.auth,
        retry     = plan.retry,
        is_stream = is_stream(plan.response),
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
) -> Call:
    """Return a call for an absolute URL, client configuration applied.

    A query parameter or header named here replaces the client's default
    of the same name instead of being sent beside it.

    Parameters
    ----------
    defaults
        Whether to add the client's default query parameters. False sends
        a URL an API supplied exactly as it was given.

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
    )


def encode_argument(
    runtime: Runtime,
    spec:    ArgumentSpec,
    value:   object,
) -> list[tuple[str, str]]:
    """Return one query argument as the pairs it sends.

    Raises
    ------
    `RequestValidationError`
        If a `Query(spread=True)` argument is not a model or a mapping.
    """
    marker = spec.marker
    assert isinstance(marker, Query)

    if value is None:
        return [(spec.wire, "")] if marker.send_none else []
    if not marker.spread:
        return encode_query(spec.wire, value, marker.style, marker.render)

    fields = to_builtins(runtime, value)
    if not isinstance(fields, dict):
        raise RequestValidationError(
            f"argument {spec.name!r} spreads into query parameters, so it "
            f"must be a model or a mapping, got {type(value).__name__}",
        )
    return [
        pair for name, item in fields.items() if item is not None
        for pair in encode_query(name, item, marker.style, marker.render)
    ]


def encode_body(
    runtime: Runtime,
    value:   object,
    media:   str,
) -> tuple[bytes | None, Mapping[str, Any] | None]:
    """Return one body as its bytes or its multipart parts.

    Exactly one is set, and neither is where `value` is `None`.
    """
    if value is None:
        return None, None
    media = bare_media(media)
    if media == "multipart/form-data":
        parts = value if isinstance(value, dict) else {"file": value}
        return None, {name: encode_part(part) for name, part in parts.items()}
    if isinstance(value, bytes):
        return value, None
    if isinstance(value, str) and media.startswith("text/"):
        return value.encode("utf-8"), None

    codec = find_codec(runtime.codecs, media)
    if codec is None:
        return runtime.adapter.encode(value), None
    return codec.encode(to_builtins(runtime, value)), None


def encode_part(part: Any) -> Any:
    """Return one multipart value, a scalar becoming a plain field.

    Bytes, open files and ``(name, content)`` tuples are files, and are
    returned unchanged.
    """
    if isinstance(part, (str, int, float, date, time, Enum)):
        return None, query_scalar(part)
    return part


def to_builtins(runtime: Runtime, value: object) -> Any:
    """Return a model as plain values, as its adapter would write them.

    Goes through JSON, so aliases, omitted fields and date formats match
    what the same model sends as a JSON body.
    """
    return json.loads(runtime.adapter.encode(value))


def check_fixed(name: str, declared: object, supplied: object) -> None:
    """Raise if a call contradicts a value its mount fixed.

    Compared as path text, so an enum member and its value agree.
    """
    if encode_segment(declared) != encode_segment(supplied):
        raise RequestValidationError(
            f"path parameter {name!r} is fixed to {declared!r} by the mount "
            f"and cannot be {supplied!r}",
        )


# ── Responses ────────────────────────────────────────────────────────────────

def process_response(
    plan:    RequestPlan,
    runtime: Runtime,
    reply:   Reply,
) -> Any:
    """Return the operation's result, or raise for a rejected status.

    Raises
    ------
    `HTTPStatusError`
        If the status is not the one the operation accepts. The subclass
        comes from the operation's own error map first, then each
        component's from the innermost out, then the client's, then the
        framework defaults.
    `ResponseDecodingError`
        If the operation declares a media type and the body has another.
    """
    if not isinstance(reply, Response):
        return reply
    if not plan.accepts(reply.status_code):
        raise response_error(reply, plan.errors)

    check_media_type(plan.media_type, reply)
    return decode_body(runtime, reply, plan.response)


def decode_result(
    runtime: Runtime,
    reply:   Reply,
    model:   Any,
    errors:  Mapping[int, ErrorRule],
) -> Any:
    """Return an undeclared call's result, or raise for a rejected status.

    The counterpart of `process_response` for a followed URL and for an
    imperative request, neither of which has a plan. Any 2xx is accepted.

    Raises
    ------
    `HTTPStatusError`
        If the status is not a 2xx.
    """
    if not isinstance(reply, Response):
        return reply
    if not accepts_any_2xx(reply.status_code):
        raise response_error(reply, errors)
    return decode_body(runtime, reply, model)


def check_media_type(declared: str | None, response: Response) -> None:
    """Raise if a body is labelled as something an operation did not ask for.

    Parameters such as a version or charset are not compared. An
    unlabelled body passes, and so does an empty one.
    """
    actual = response.media_type
    if (declared is None or response.is_empty
            or actual in (None, UNLABELLED_MEDIA, bare_media(declared))):
        return
    raise ResponseDecodingError(
        f"{response.request} was declared to return {declared}, but the "
        f"response is {actual}",
    )


def decode_body(
    runtime:  Runtime,
    response: Response,
    model:    Any,
) -> Any:
    """Return one response body decoded into `model`.

    `None`, `bytes`, `str`, `Response` and `Result` are answered here,
    since none is a model an adapter could build. Anything else goes to
    the codec for the body's media type and then to the adapter, or to
    the adapter alone where no codec claims it.

    Returns
    -------
    `Any`
        The decoded value, or `None` where the response carries no body
        whatever `model` declares.

    Raises
    ------
    `ConfigurationError`
        If a codec decoded the body and the adapter cannot build a model
        from plain values.
    """
    if model is None or model is type(None):
        return None
    if model is bytes:
        return response.content
    if model is str:
        return response.text()
    if model is Response:
        return response
    if get_origin(model) is Result:
        inner = get_args(model)[0]
        return Result(decode_body(runtime, response, inner), response)
    if response.is_empty:
        return None

    codec = find_codec(runtime.codecs, response.media_type)
    if codec is None:
        return runtime.adapter.decode(response.content, model)

    value = codec.decode(response.content, response.charset)
    if not isinstance(runtime.adapter, ModelConverter):
        raise ConfigurationError(
            f"{type(runtime.adapter).__name__} has no convert(), so it "
            f"cannot build a model from a {response.media_type} body",
        )
    return runtime.adapter.convert(value, model)
