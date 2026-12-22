from __future__ import annotations

from .base import EndpointError


__all__ = (
    "DeadlineExceededError",
    "EndpointTimeoutError",
    "TransportError",
)


class TransportError(EndpointError):
    """The network call failed before a response arrived.

    Wraps the underlying transport's own error, which stays available as
    `__cause__`.
    """


class EndpointTimeoutError(TransportError):
    """A single network call exceeded its timeout."""


class DeadlineExceededError(EndpointError):
    """A whole operation exceeded its deadline, retries included.

    Distinct from `EndpointTimeoutError`, which covers one attempt.
    """
