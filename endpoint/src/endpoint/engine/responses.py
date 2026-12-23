from __future__ import annotations
from typing import TYPE_CHECKING, get_origin, get_args, Union
from types import NoneType, UnionType

from endpoint.errors import (
    ConfigurationError,
    DefinitionError,
)
from endpoint.messages import (
    AsyncStream,
    Response,
    Result,
    Stream,
)
from endpoint.adapters import (
    ModelConverter,
    open_alias,
)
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
    "check_response",
    "decode_result",
    "plain_model",
    "decode_body",
    "is_stream",
)


def is_stream(model: Any) -> bool:
    """Return whether a declared response asks for an open body."""
    plain = plain_model(model)
    return plain is Stream or plain is AsyncStream


def plain_model(model: Any) -> Any:
    """Return a declared response with aliases opened and `None` left out.

    ``bytes | None`` gives `bytes`. A union of several types is returned
    whole.
    """
    opened = open_alias(model)
    if get_origin(opened) not in (Union, UnionType):
        return opened
    members = [item for item in get_args(opened) if item is not NoneType]
    return open_alias(members[0]) if len(members) == 1 else opened


def check_response(model: Any) -> None:
    """Raise if a declared response is a `Result` that cannot be built.

    Raises
    ------
    `DefinitionError`
        If it does not say what it holds, or holds a stream, which has a
        `response` of its own.
    """
    plain = plain_model(model)
    if plain is Result:
        raise DefinitionError(
            "Result does not say what it holds; write Result[Model], or "
            "Response for the response alone",
        )
    if get_origin(plain) is Result and is_stream(get_args(plain)[0]):
        raise DefinitionError(
            f"{plain!r} holds a stream; return the stream alone and read "
            f"its .response",
        )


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
    since none is a model an adapter could build, and so is a union of
    one with `None`. Anything else goes to the codec for the body's media
    type and then to the adapter, or to the adapter alone where no codec
    claims it.

    Returns
    -------
    `Any`
        The decoded value, or `None` where the response carries no body.
        A plain `bytes` or `str` is then empty instead.

    Raises
    ------
    `ConfigurationError`
        If a codec decoded the body and the adapter cannot build a model
        from plain values.
    """
    plain = plain_model(model)
    if plain is None or plain is NoneType:
        return None
    if plain is Response:
        return response
    if get_origin(plain) is Result:
        inner = get_args(plain)[0]
        return Result(decode_body(runtime, response, inner), response)

    is_text = plain is bytes or plain is str
    if response.is_empty and not (is_text and plain is open_alias(model)):
        return None
    if is_text:
        return response.content if plain is bytes else response.text()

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
