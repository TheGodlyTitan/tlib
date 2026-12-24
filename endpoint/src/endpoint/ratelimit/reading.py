from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from typing import Final
    from endpoint.messages import Response


__all__ = (
    "integer_header",
    "RateLimit",
)

LIMIT_HEADER:     Final[str] = "x-ratelimit-limit"
"""Default header for the maximum number of requests allowed."""

REMAINING_HEADER: Final[str] = "x-ratelimit-remaining"
"""Default header for the number of requests remaining."""

RESET_HEADER:     Final[str] = "x-ratelimit-reset"
"""Default header for when the rate limit window resets."""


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
    def read(
        cls,
        response:  Response,
        *,
        limit:     str = "x-ratelimit-limit",
        remaining: str = "x-ratelimit-remaining",
        reset:     str = "x-ratelimit-reset",
    ) -> RateLimit:
        """Return the allowance one response reports.

        Parameters
        ----------
        limit, remaining, reset
            The header each number is read from, in any case.
        """
        return cls(
            limit     = integer_header(response, limit),
            remaining = integer_header(response, remaining),
            reset     = integer_header(response, reset),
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
        of = "" if self.limit is None else f"/{self.limit}"
        return f"{self.remaining}{of} requests remaining"
