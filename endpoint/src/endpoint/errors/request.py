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

    Arguments are checked before anything is sent. Over HTTP/1.1 a
    transport finds a ``Content-Length`` that does not match the body only
    while sending, when the server may already have the request, or part
    of it.
    """


class RequestEncodingError(RequestError):
    """A request body could not be encoded."""
