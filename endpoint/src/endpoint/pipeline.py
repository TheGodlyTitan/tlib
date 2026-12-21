"""Holds request construction and response processing, both mode-free.

Everything between "a caller supplied arguments" and "a transport has a
request", and between "a transport returned a response" and "the caller
has a result", lives here. None of it blocks and none of it awaits, so
the blocking and awaiting operation descriptors share all of it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .errors import RequestValidationError, status_error
from .params import encode_query, Location, Query

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import Any

    from .binding import BindingPlan
    from .errors import HTTPStatusError
    from .response import Response
    from .runtime import Runtime
    from .paths import PathTemplate


__all__ = (
    "decode_followed",
    "process_response",
    "decode_body",
    "build_request",
    "RequestPlan",
)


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
    """

    __slots__ = (
        "media_type",
        "response",
        "binding",
        "errors",
        "method",
        "status",
        "path",
        "auth",
    )

    def __init__(
        self,
        method:     str,
        path:       PathTemplate,
        binding:    BindingPlan,
        response:   Any,
        status:     int | None,
        errors:     Mapping[int, type[HTTPStatusError]],
        auth:       bool,
        media_type: str | None,
    ) -> None:
        self.method     = method
        self.path       = path
        self.binding    = binding
        self.response   = response
        self.status     = status
        self.errors     = errors
        self.auth       = auth
        self.media_type = media_type

    def accepts(self, status_code: int) -> bool:
        """Return whether `status_code` is this operation's success case."""
        if self.status is not None:
            return status_code == self.status
        return 200 <= status_code < 300


def build_request(
    plan:    RequestPlan,
    runtime: Runtime,
    bound:   Mapping[str, object],
    args:    Sequence[object],
    kwargs:  Mapping[str, object],
) -> Any:
    """Return the request one call resolves to.

    Values from `bound` fill path placeholders the call did not supply,
    which is how a component bound with `.bind()` feeds its children.
    Credentials are applied last so nothing downstream disturbs a
    signature.

    Raises
    ------
    `RequestValidationError`
        If the arguments do not satisfy the declaration, or a path
        placeholder has no value from either source.
    """
    from .request import Request

    supplied = plan.binding.arguments(args, kwargs)

    path_values: dict[str, object] = dict(bound)
    query:   list[tuple[str, str]] = []
    headers: dict[str, str]        = dict(runtime.headers)
    content: bytes | None          = None
    files:   Mapping[str, Any] | None = None

    for spec in plan.binding.specs:
        value = supplied.get(spec.name)

        match spec.location:
            case Location.PATH:
                path_values[spec.wire] = value

            case Location.QUERY:
                marker = spec.marker
                style  = marker.style if isinstance(marker, Query) else None
                if value is None and not getattr(marker, "send_none", False):
                    continue
                if style is None:
                    query.append((spec.wire, str(value)))
                else:
                    query.extend(encode_query(spec.wire, value, style))

            case Location.HEADER:
                if value is not None:
                    headers[spec.wire] = str(value)

            case Location.BODY:
                if value is None:
                    continue
                media = getattr(spec.marker, "media_type", "application/json")
                if media == "multipart/form-data":
                    files = value if isinstance(value, dict) else {"file": value}
                else:
                    content = runtime.adapter.encode(value)
                    headers.setdefault("Content-Type", media)

    missing = sorted(
        name for name in plan.path.params
        if path_values.get(name) is None
    )
    if missing:
        listed = ", ".join(missing)
        raise RequestValidationError(
            f"{plan.method} {plan.path.template} is missing a value for "
            f"{listed}; supply it as an argument or with .bind()",
        )

    request = Request(
        method  = plan.method,
        url     = runtime.url_for(plan.path.render(path_values)),
        params  = (*runtime.query_params, *query),
        headers = headers,
        content = content,
        files   = files,
        timeout = runtime.timeout,
    )

    if plan.auth and runtime.auth is not None:
        request = runtime.auth.apply(request)

    return request


def process_response(
    plan:     RequestPlan,
    runtime:  Runtime,
    response: Response,
) -> Any:
    """Return the operation's result, or raise for a rejected status.

    A declared response model is applied by the runtime's adapter. An
    operation declaring `None` as its model returns the `Response`
    itself when its media type is not JSON, and the decoded body
    otherwise.

    The runtime's `on_response` observer, where one is set, is called
    before the status is judged, so an observer tracking rate-limit
    headers or counting spend sees a rejected response too.

    Raises
    ------
    `HTTPStatusError`
        If the status is not the one the operation accepts. The subclass
        comes from the operation's own error map first, then the
        component's, then the framework defaults.
    """
    if runtime.on_response is not None:
        runtime.on_response(response)

    if not plan.accepts(response.status_code):
        error = status_error(response.status_code, plan.errors)
        raise error(
            f"{response.request} returned {response.status_code}",
            response,
        )

    return decode_body(runtime, response, plan.response)


def decode_body(
    runtime:  Runtime,
    response: Response,
    model:    Any,
) -> Any:
    """Return one response body decoded into `model`.

    Four models are answered here rather than by the adapter, since none
    of them is a model an adapter could build: `None` discards the body,
    `bytes` and `str` return it raw or decoded, and `Response` returns
    the response itself so a caller can read its headers.

    Returns
    -------
    `Any`
        The decoded value, or `None` where the response carries no body
        whatever `model` declares.
    """
    if model is None:
        return None

    if model is bytes:
        return response.content

    if model is str:
        return response.text()

    from .response import Response as ResponseType

    if model is ResponseType:
        return response

    if response.is_empty:
        return None

    return runtime.adapter.decode(response.content, model)


def decode_followed(
    runtime:  Runtime,
    response: Response,
    model:    Any,
) -> Any:
    """Return a followed URL's body, or raise for a rejected status.

    The counterpart of `process_response` for a URL that came from a
    response body rather than from a declaration. No operation declared
    it, so there is no per-operation error map and no declared success
    status: any 2xx is accepted and the framework's own status mapping
    decides the rest.

    Raises
    ------
    `HTTPStatusError`
        If the status is not a 2xx.
    """
    if runtime.on_response is not None:
        runtime.on_response(response)

    if not 200 <= response.status_code < 300:
        error = status_error(response.status_code)
        raise error(
            f"{response.request} returned {response.status_code}",
            response,
        )

    return decode_body(runtime, response, model)
