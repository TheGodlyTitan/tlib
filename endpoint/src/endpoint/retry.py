"""Holds the policy deciding whether and when an attempt is repeated.

A policy only judges an outcome. Whether a request may be repeated at
all, given its method, its idempotency key and its body, is decided by
`execution.py` before a policy is asked.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from threading import Lock
from random import uniform

from .errors import ConfigurationError

if TYPE_CHECKING:
    from .response import Response


__all__ = (
    "RETRY_STATUSES",
    "RetryBudget",
    "RetryPolicy",
)


RETRY_STATUSES: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})
"""Statuses that usually clear on their own."""


class RetryBudget:
    """Limits retries across every call sharing it.

    Each retry spends one token and each success earns a fraction back,
    so a healthy API retries freely while a failing one stops being sent
    a multiple of its normal traffic.

    Parameters
    ----------
    capacity
        Tokens held when full, which is also the starting balance.
    refill
        Tokens one successful response earns.
    """

    def __init__(self, capacity: float = 10.0, refill: float = 0.1) -> None:
        self.capacity = capacity
        self.refill   = refill
        self.tokens   = capacity
        self._lock    = Lock()

    def spend(self) -> bool:
        """Take one token, returning whether one was available."""
        with self._lock:
            if self.tokens < 1:
                return False
            self.tokens -= 1
            return True

    def earn(self) -> None:
        """Return part of a token after a success."""
        with self._lock:
            self.tokens = min(self.capacity, self.tokens + self.refill)


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """How often to repeat a failed attempt, and how long to wait.

    Attributes
    ----------
    max_attempts : `int`
        Attempts in total, the first included.
    base_delay : `float`
        Upper bound in seconds of the first wait, doubled for each one
        after. The wait itself is drawn at random below the bound.
    max_delay : `float`
        Longest wait in seconds. A ``Retry-After`` beyond it ends the
        call instead of being shortened.
    budget : `RetryBudget` | `None`
        Shared limit on retries. `None` limits each call alone.
    """

    max_attempts: int                = 3
    base_delay:   float              = 0.5
    max_delay:    float              = 30.0
    statuses:     frozenset[int]     = RETRY_STATUSES
    budget:       RetryBudget | None = None

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ConfigurationError("RetryPolicy needs at least one attempt")

    def should_retry(self, response: Response) -> bool:
        """Return whether this response is worth another attempt.

        Override to read an API's own signal, such as a header saying
        whether to retry.
        """
        return response.status_code in self.statuses

    def next_delay(
        self,
        attempt:  int,
        response: Response | None,
    ) -> float | None:
        """Return seconds to wait after `attempt`, or `None` to stop.

        Parameters
        ----------
        attempt
            The attempt that just ended, counted from one.
        response
            What it returned. `None` where no response arrived.
        """
        if attempt >= self.max_attempts:
            return None

        requested = response.retry_after if response is not None else None
        if requested is not None:
            return requested if requested <= self.max_delay else None

        ceiling = min(self.max_delay, self.base_delay * 2 ** (attempt - 1))
        return uniform(0, ceiling)
