"""Holds the reader for the rate-limit headers most APIs report.

``X-RateLimit-Limit``, ``X-RateLimit-Remaining`` and
``X-RateLimit-Reset`` are a convention rather than a standard, so any of
them may be absent and each reads as unknown when it is.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from .messages import Response


__all__ = (
    "RateLimitTracker",
    "integer_header",
    "RateLimit",
)


@dataclass(frozen=True, slots=True)
class RateLimit:
    """One reading of an API's allowance, taken from one response.

    Attributes
    ----------
    limit : `int` | `None`
        Requests allowed in the window. `None` where not reported.
    remaining : `int` | `None`
        Requests left in it. `None` where not reported.
    reset : `int` | `None`
        When the window resets, as the API spells it: usually a Unix
        timestamp, sometimes seconds from now.
    """

    limit:     int | None = None
    remaining: int | None = None
    reset:     int | None = None

    @classmethod
    def read(cls, response: Response) -> RateLimit:
        """Return the allowance one response reports."""
        return cls(
            limit     = integer_header(response, "x-ratelimit-limit"),
            remaining = integer_header(response, "x-ratelimit-remaining"),
            reset     = integer_header(response, "x-ratelimit-reset"),
        )

    @property
    def is_known(self) -> bool:
        """Return whether the response carried a usable reading."""
        return self.remaining is not None

    @property
    def used(self) -> int | None:
        """Return requests spent in this window, or `None` if unknown."""
        if self.limit is None or self.remaining is None:
            return None
        return self.limit - self.remaining

    @property
    def is_exhausted(self) -> bool:
        """Return whether the allowance is spent; False where unknown."""
        return self.remaining is not None and self.remaining <= 0

    def is_below(self, threshold: int) -> bool:
        """Return whether fewer than `threshold` requests remain.

        False where the reading is unknown.
        """
        return self.remaining is not None and self.remaining < threshold

    def __str__(self) -> str:
        if not self.is_known:
            return "rate limit unknown"
        return f"{self.remaining}/{self.limit} requests remaining"


class RateLimitTracker:
    """Keeps the latest allowance reading, and counts responses.

    Pass one to a client as its `on_response` observer.

    Notes
    -----
    Holds one reading, not a history, so a client shared across tasks
    reports whichever response landed last.
    """

    def __init__(self) -> None:
        self.current   = RateLimit()
        self.responses = 0

    def __call__(self, response: Response) -> None:
        """Record one response's allowance headers."""
        self.responses += 1
        reading = RateLimit.read(response)
        if reading.is_known:
            self.current = reading

    def __str__(self) -> str:
        return f"{self.responses} response(s), {self.current}"


def integer_header(response: Response, name: str) -> int | None:
    """Return one header as an integer, or `None` if absent or not a number.

    A decimal spelling such as ``600.0`` is accepted, since some APIs
    send one.
    """
    raw = response.headers.get(name)
    if raw is None:
        return None
    try:
        return int(float(raw))
    except (ValueError, OverflowError):
        return None
