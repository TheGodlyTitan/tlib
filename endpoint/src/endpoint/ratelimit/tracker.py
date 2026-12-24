from __future__ import annotations
from typing import TYPE_CHECKING

from .reading import (
    REMAINING_HEADER,
    LIMIT_HEADER,
    RESET_HEADER,
    RateLimit,
)

if TYPE_CHECKING:
    from endpoint.messages import Response


__all__ = (
    "RateLimitTracker",
)


class RateLimitTracker:
    """Keeps the latest allowance reading, and counts responses.

    Pass one to a client as its `on_response` observer.

    Parameters
    ----------
    limit, remaining, reset
        The header each number is read from, in any case.

    Notes
    -----
    Holds one reading, not a history, so a client shared across tasks
    reports whichever response landed last.
    """

    def __init__(
        self,
        *,
        limit:     str = LIMIT_HEADER,
        remaining: str = REMAINING_HEADER,
        reset:     str = RESET_HEADER,
    ) -> None:
        self.limit     = limit
        self.remaining = remaining
        self.reset     = reset
        self.current   = RateLimit()
        self.responses = 0

    def __call__(self, response: Response) -> None:
        """Record one response's allowance headers."""
        self.responses += 1
        reading = RateLimit.read(
            response,
            limit     = self.limit,
            remaining = self.remaining,
            reset     = self.reset,
        )
        if reading.is_known:
            self.current = reading

    def __str__(self) -> str:
        return f"{self.responses} response(s), {self.current}"
