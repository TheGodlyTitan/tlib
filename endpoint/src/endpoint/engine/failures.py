from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from functools import partial

from endpoint.errors import response_error
from endpoint.codecs import find_codec

from .log import LOG

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.codecs import Codec
    from endpoint.errors import (
        HTTPStatusError,
        ErrorRule,
    )
    from endpoint.messages import Response
    from .runtime import Runtime


__all__ = (
    "status_failure",
    "with_decoder",
    "decode_error",
    "read_message",
)


def status_failure(
    runtime:  Runtime,
    response: Response,
    rules:    Mapping[int, ErrorRule],
    expected: int | None = None,
) -> HTTPStatusError:
    """Return the exception one rejected response becomes.

    Its body is decoded, and the client's `error_message` called, only
    when the exception is asked for either.

    Parameters
    ----------
    expected
        The one status the operation accepts. `None` where any 2xx is.
    """
    readable       = with_decoder(runtime, response)
    base           = runtime.error_base
    error          = response_error(readable, rules, base, expected)
    error._explain = partial(read_message, runtime, readable)
    return error


def with_decoder(runtime: Runtime, response: Response) -> Response:
    """Return `response` with an `error_body` the client's codecs read.

    Only the codecs go with it, so it can be copied and pickled, and
    carries none of the client's credentials.
    """
    codecs = dict(runtime.codecs)
    return replace(response, _decode=partial(decode_error, codecs))


def decode_error(
    codecs: Mapping[str, Codec | None], response: Response,
) -> Any:
    """Return an error body as plain values, or `None` if it has none.

    JSON is tried whatever the label says, since servers mislabel their
    error bodies, and then the client's codec for the media type.
    """
    body = response.json_or_none()
    if body is not None or response.is_empty:
        return body
    codec = find_codec(codecs, response.media_type)
    if codec is None:
        return None
    try:
        return codec.decode(response.content, response.charset)
    except Exception as exc:
        LOG.debug("an error body did not decode: %s", type(exc).__name__)
        return None


def read_message(runtime: Runtime, response: Response) -> str | None:
    """Return the client's reading of an error body, or `None`.

    Never raises: a body of an unexpected shape must not hide the
    failure it came with.
    """
    if runtime.error_message is None:
        return None
    body = response.error_body
    if body is None:
        return None
    try:
        message = runtime.error_message(body)
    except Exception as exc:
        LOG.debug("error_message raised %s", type(exc).__name__)
        return None
    return message if isinstance(message, str) and message else None
