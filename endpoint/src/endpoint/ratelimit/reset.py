from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from math import isfinite
from time import time

from endpoint.messages import read_http_date

from .reading import (
    REMAINING_HEADER, 
    RESET_HEADER, 
    integer_header,
)

if TYPE_CHECKING:
    from endpoint.messages import Response


__all__ = (
    "RateLimitReset",
)


@dataclass(frozen=True, slots=True)
class RateLimitReset:
    """Reads how long until a spent allowance resets, from two headers.

    Pass one to a `RetryPolicy` as its `reset_after`, for an API that
    reports a reset and sends no ``Retry-After``.

    Attributes
    ----------
    remaining : `str`
        The header counting the requests left.
    reset : `str`
        The header saying when the allowance resets.
    in_seconds : `bool`
        Whether `reset` is a number of seconds from now. False reads it
        as a Unix timestamp, measured from the response's own ``Date``
        where it has one, so a wrong local clock does not matter.
    """

    remaining:  str  = REMAINING_HEADER
    reset:      str  = RESET_HEADER
    in_seconds: bool = False

    def __call__(self, response: Response) -> float | None:
        """Return the seconds to wait, or `None` if nothing says to."""
        left = integer_header(response, self.remaining)
        if left is None or left > 0:
            return None
        # Not `integer_header`: a cut fraction would end the wait early.
        try:
            reset = float(response.headers.get(self.reset, ""))
        except ValueError:
            return None
        if not isfinite(reset):
            return None
        if self.in_seconds:
            return max(0.0, reset)
        sent = read_http_date(response.headers.get("date", ""))
        now  = time() if sent is None else sent.timestamp()
        return max(0.0, reset - now)
