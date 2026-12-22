from __future__ import annotations
from threading import Lock


__all__ = (
    "RetryBudget",
)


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
