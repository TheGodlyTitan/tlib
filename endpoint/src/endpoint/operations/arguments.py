from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import RequestValidationError
from endpoint.messages import (
    RequestOptions,
    merge_headers,
    encode_query,
    render_named,
    name_text,
    check_fixed,
    JSON_MEDIA,
)
from endpoint.params import (
    Location,
    Query,
)
from endpoint.engine import (
    to_builtins,
    build_call,
    is_stream,
)

if TYPE_CHECKING:
    from collections.abc import Container, Sequence, Mapping
    from endpoint.engine import (
        Runtime,
        Call,
    )
    from endpoint.binding import ArgumentSpec
    from .plan import RequestPlan


__all__ = (
    "encode_argument",
    "fill_values",
    "plan_call",
)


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

    path_values = fill_values(plan.binding.path, supplied, bound, fixed)

    query:   list[tuple[str, str]] = []
    headers: dict[str, str]        = {}
    body:    object                = None
    media                          = JSON_MEDIA

    for spec in plan.binding.specs:
        if spec.location is Location.PATH or spec.name not in supplied:
            continue
        value  = supplied[spec.name]
        marker = spec.marker

        match spec.location:
            case Location.QUERY:
                query.extend(encode_argument(runtime, spec, value))
            case Location.HEADER:
                if value is not None:
                    headers[spec.wire] = render_named(
                        spec.wire, value, marker.render,
                    )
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

    accept  = {} if plan.media_type is None else {"Accept": plan.media_type}
    headers = merge_headers(merge_headers(accept, plan.headers), headers)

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
        errors    = plan.errors,
    )


def fill_values(
    specs:    Sequence[ArgumentSpec],
    supplied: Mapping[str, object],
    bound:    Mapping[str, object],
    fixed:    Container[str],
) -> dict[str, object]:
    """Return the value of each path placeholder, encoded by its marker.

    A supplied value replaces a bound one, unless a mount fixed it.

    Parameters
    ----------
    specs
        The operation's path arguments.

    Raises
    ------
    `RequestValidationError`
        If a supplied value contradicts one in `fixed`.
    """
    values = dict(bound)
    for spec in specs:
        held  = encode_path(spec, bound.get(spec.wire))
        value = held
        if spec.name in supplied:
            value = encode_path(spec, supplied[spec.name])
            if spec.wire in fixed:
                check_fixed(spec.wire, held, value)
        values[spec.wire] = value
    return values


def encode_path(spec: ArgumentSpec, value: object) -> object:
    """Return one path value, through its marker's encoder if it has one."""
    if value is None or spec.marker.encoder is None:
        return value
    return spec.marker.encoder(value)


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
        # A spread argument has no name of its own to send empty.
        empty = marker.send_none and not marker.spread
        return [(name_text(spec.wire), "")] if empty else []
    if not marker.spread:
        return encode_query(spec.wire, value, marker.style, marker.render)

    try:
        fields = to_builtins(runtime, value)
    except (ValueError, RecursionError):
        # Bytes are read as JSON. The parser's error holds all of them, so it
        # is dropped here and is not even the context of the one raised.
        fields = None
    if not isinstance(fields, dict):
        raise RequestValidationError(
            f"argument {spec.name!r} spreads into query parameters, so it "
            f"must be a model or a mapping, got {type(value).__name__}",
        )
    return [
        pair for name, item in fields.items() if item is not None
        for pair in encode_query(name, item, marker.style, marker.render)
    ]
