from __future__ import annotations
from typing import TYPE_CHECKING, get_origin, get_args

from endpoint.errors import ConfigurationError
from endpoint.messages import (
    AsyncStream,
    Response,
    Result,
    Stream,
)
from endpoint.adapters import ModelConverter
from endpoint.codecs import find_codec

from .call import accepts_any_2xx
from .failures import status_failure

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from .reply import Reply
    from .runtime import Runtime


__all__ = (
    "decode_result",
    "decode_body",
    "is_stream",
)


def is_stream(model: Any) -> bool:
    """Return whether a declared response asks for an open body."""
    return model is Stream or model is AsyncStream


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
        raise status_failure(runtime, reply, errors)
    return decode_body(runtime, reply, model)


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
