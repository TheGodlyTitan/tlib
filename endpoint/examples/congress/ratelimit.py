"""Tracks the hourly allowance api.data.gov reports on every response.

The gateway allows 5,000 requests an hour and reports the state of that
allowance in two headers on every response:

| Header | Meaning |
|---|---|
| ``X-RateLimit-Limit`` | Requests allowed in the window |
| ``X-RateLimit-Remaining`` | Requests left in it |

It sends no ``Retry-After``, so a 429 says nothing about when to try
again. Watching `remaining` fall is the only way to see one coming.

This is a worked example of Endpoint's `on_response` observer: the
headers are on every response, including a rejected one, and an
operation returning a model has already discarded them by the time a
caller sees it. The observer reads them before that happens.

``docs/observers.md`` states the observer contract.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from endpoint import Response


__all__ = (
    "HOURLY_ALLOWANCE",
    "RateLimitTracker",
    "RateLimit",
)


HOURLY_ALLOWANCE = 5000
"""Requests api.data.gov allows per hour, as its documentation states."""

LIMIT_HEADER     = "x-ratelimit-limit"
REMAINING_HEADER = "x-ratelimit-remaining"


@dataclass(frozen=True, slots=True)
class RateLimit:
    """One reading of the allowance, taken from one response.

    Attributes
    ----------
    limit : `int` | `None`
        Requests allowed in the window. `None` where the header was
        absent, which a cached or mocked response may be.
    remaining : `int` | `None`
        Requests left. `None` where the header was absent.
    """

    limit:     int | None = None
    remaining: int | None = None

    @classmethod
    def read(cls, response: Response) -> RateLimit:
        """Return the allowance one response reports.

        Both fields are `None` where the headers are absent or not
        integers, so a response from a mock transport reads as unknown
        rather than as zero.
        """
        return cls(
            limit     = integer_header(response, LIMIT_HEADER),
            remaining = integer_header(response, REMAINING_HEADER),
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
        """Return whether the allowance is spent.

        False where the reading is unknown: an absent header is not
        evidence of exhaustion.
        """
        return self.remaining is not None and self.remaining <= 0

    def is_below(self, threshold: int) -> bool:
        """Return whether fewer than `threshold` requests remain.

        False where the reading is unknown, for the same reason
        `is_exhausted` is.

        Parameters
        ----------
        threshold
            Requests remaining, below which this returns True.
        """
        return self.remaining is not None and self.remaining < threshold

    def __str__(self) -> str:
        if not self.is_known:
            return "rate limit unknown"
        return f"{self.remaining}/{self.limit} requests remaining"


class RateLimitTracker:
    """Keeps the most recent allowance reading, and counts responses.

    Pass one to a client as its `on_response` observer:

    Examples
    --------
    .. code-block:: python

        tracker = RateLimitTracker()
        client  = Congress(api_key=key, on_response=tracker)

        await client.bills.search(limit=5)
        print(tracker.current)            # 4999/5000 requests remaining

    Notes
    -----
    Holds one reading, not a history, so a client shared across tasks
    reports whichever response landed last.
    """

    def __init__(self) -> None:
        self.current   = RateLimit()
        self.responses = 0

    def __call__(self, response: Response) -> None:
        """Record one response's allowance headers.

        Satisfies Endpoint's `ResponseObserver`: it reads and returns,
        never blocking and never raising.
        """
        self.responses += 1
        reading = RateLimit.read(response)
        if reading.is_known:
            self.current = reading

    def __str__(self) -> str:
        return f"{self.responses} response(s), {self.current}"


def integer_header(response: Response, name: str) -> int | None:
    """Return one header parsed as an integer, or `None`.

    `None` covers an absent header and a present one that is not a
    number, since neither is a reading a caller can act on.
    """
    raw = response.headers.get(name)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None
