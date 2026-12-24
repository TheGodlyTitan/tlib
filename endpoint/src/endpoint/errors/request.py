from __future__ import annotations

from .base import EndpointError


__all__ = (
    "RequestValidationError",
    "RequestEncodingError",
    "RequestError",
)


class RequestError(EndpointError):
    """A request could not be built, or the client refused to send it.

    A refused or dropped connection is a `TransportError`, which is not a
    `RequestError`.
    """


class RequestValidationError(RequestError):
    """Supplied arguments do not satisfy an operation's declaration.

    Raised before any network call, so a request that fails this way
    never leaves the process and never costs quota.
    """


class RequestEncodingError(RequestError):
    """A request body could not be encoded."""
