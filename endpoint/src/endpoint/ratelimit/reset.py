from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from time import time

from endpoint.messages import read_http_date

from .reading import integer_header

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

    remaining:  str  = "x-ratelimit-remaining"
    reset:      str  = "x-ratelimit-reset"
    in_seconds: bool = False

    def __call__(self, response: Response) -> float | None:
        """Return the seconds to wait, or `None` if nothing says to."""
        left  = integer_header(response, self.remaining)
        reset = integer_header(response, self.reset)
        if left is None or left > 0 or reset is None:
            return None
        if self.in_seconds:
            return max(0.0, float(reset))
        sent = read_http_date(response.headers.get("date", ""))
        now  = time() if sent is None else sent.timestamp()
        return max(0.0, reset - now)
