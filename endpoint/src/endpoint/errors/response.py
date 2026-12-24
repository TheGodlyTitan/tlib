from __future__ import annotations

from .base import EndpointError


__all__ = (
    "ResponseValidationError",
    "ResponseDecodingError",
    "ResponseError",
)


class ResponseError(EndpointError):
    """A response arrived but could not be turned into a result."""


class ResponseDecodingError(ResponseError):
    """A response body was not valid for its declared media type."""


class ResponseValidationError(ResponseError):
    """A decoded body did not satisfy the operation's response model.

    Also raised when the operation's `unwrap` could not read the model.
    What the adapter or `unwrap` raised stays available as `__cause__`.
    """
