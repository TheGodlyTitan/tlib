from __future__ import annotations

from .base import EndpointError


__all__ = (
    "DeadlineExceededError",
    "EndpointTimeoutError",
    "TransportError",
)


class TransportError(EndpointError):
    """The network call failed before the whole response arrived.

    The server may have acted on the request, and a stream may raise this
    after its status. The underlying transport's own error is usually
    `__cause__`; it is left out where its text may quote a header or a
    password.
    """


class EndpointTimeoutError(TransportError):
    """A single network call exceeded its timeout."""


class DeadlineExceededError(EndpointError):
    """A whole operation exceeded its deadline, retries included.

    Distinct from `EndpointTimeoutError`, which covers one attempt.
    """
