from __future__ import annotations
from threading import Lock
from math import isfinite

from endpoint.errors import ConfigurationError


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

    Raises
    ------
    `ConfigurationError`
        If either is negative, infinite, NaN, or a number no `float` can
        hold.
    """

    def __init__(self, capacity: float = 10.0, refill: float = 0.1) -> None:
        for name, value in (("capacity", capacity), ("refill", refill)):
            try:
                is_usable = isfinite(value) and value >= 0
            except (OverflowError, ValueError):
                # Python may refuse to write out a number this long.
                raise ConfigurationError(
                    f"RetryBudget {name} is not a number a float can hold",
                ) from None
            if not is_usable:
                raise ConfigurationError(
                    f"RetryBudget {name} must be a finite number of at "
                    f"least 0, got {value!r}",
                )
        self.capacity = capacity
        self.refill   = refill
        self.tokens   = capacity
        self._lock    = Lock()

    def spend(self) -> bool:
        """Take one token, returning whether one was available."""
        with self._lock:
            # Earned fractions can add up to just under 1.
            # Compared as a float, so a `Decimal` never meets one directly.
            if self.tokens < 1 and float(1 - self.tokens) > 1e-9:
                return False
            # Not a clamp to 0: this keeps the type the settings came in.
            self.tokens -= min(self.tokens, 1)
            return True

    def earn(self) -> None:
        """Return part of a token after a success."""
        with self._lock:
            self.tokens = min(self.capacity, self.tokens + self.refill)
