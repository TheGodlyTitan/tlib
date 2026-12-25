from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
import logging

from endpoint import RetryPolicy

if TYPE_CHECKING:
    from endpoint import Response


__all__ = (
    "ScrydexRetries",
)


LOG = logging.getLogger(__name__)

BACKOFF_BASE = 0.5
"""The most the first wait can be, in seconds."""

BACKOFF_CEILING = 8.0
"""The longest wait accepted before another attempt, in seconds."""


class ScrydexRetries(RetryPolicy):
    """Repeats a lost connection and a 429, and nothing else.

    A ``Retry-After`` beyond `BACKOFF_CEILING` ends the call.

    Parameters
    ----------
    max_retries : `int`
        Attempts allowed after the first.
    """

    def __init__(self, max_retries: int) -> None:
        super().__init__(
            max_attempts = 1 + max_retries,
            base_delay   = BACKOFF_BASE,
            max_delay    = BACKOFF_CEILING,
            statuses     = frozenset({429}),
        )

    # GAP-13: Endpoint has no hook for a retry, and logs one at INFO under a
    # logger of its own.
    def next_delay(
        self,
        attempt:  int,
        response: Response | None,
    ) -> float | None:
        """Return the wait before another attempt, and log it."""
        delay = super().next_delay(attempt, response)
        if delay is not None:
            LOG.warning(
                "attempt %d failed: %s; retrying in %.2fs",
                attempt, describe(response), delay,
            )
        return delay


def describe(response: Response | None) -> str:
    """Return what an attempt came to, naming its request if known."""
    if response is None:
        return "no response"
    if response.request is None:
        return str(response.status_code)
    path = urlsplit(response.request.url).path
    return f"GET {path} -> {response.status_code}"
