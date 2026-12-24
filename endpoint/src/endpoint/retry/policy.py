from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from random import uniform
from math import isfinite

from endpoint.errors import (
    ConfigurationError,
    RateLimitError,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from endpoint.errors import HTTPStatusError
    from endpoint.messages import Response
    from .budget import RetryBudget


__all__ = (
    "RETRY_STATUSES",
    "RetryPolicy",
)


RETRY_STATUSES: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})
"""Statuses that usually clear on their own."""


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
    statuses : `frozenset[int]`
        Statuses `should_retry` repeats, `RETRY_STATUSES` by default.
        Leaving out 429 also stops the repeats made only because
        ``ERRORS`` reads a status as a `RateLimitError`.
    budget : `RetryBudget` | `None`
        Shared limit on retries. `None` limits each call alone.
    reset_after : `Callable[[Response], float | None]` | `None`
        Returns the seconds until a spent allowance resets, or `None`
        where a response does not say, such as `RateLimitReset`. Asked
        only where there is no ``Retry-After``, and limited by
        `max_delay` in the same way. `None` never asks.

    Raises
    ------
    `ConfigurationError`
        If `max_attempts` is below one, or a delay is negative, infinite,
        not a number, or a number no `float` can hold.
    """

    max_attempts: int                = 3
    base_delay:   float              = 0.5
    max_delay:    float              = 30.0
    statuses:     frozenset[int]     = RETRY_STATUSES
    budget:       RetryBudget | None = None
    reset_after:  Callable[[Response], float | None] | None = None

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ConfigurationError("RetryPolicy needs at least one attempt")
        for name in ("base_delay", "max_delay"):
            wait = getattr(self, name)
            try:
                is_usable = isfinite(wait) and wait >= 0
            except (OverflowError, ValueError):
                # Python may refuse to write out a number this long.
                raise ConfigurationError(
                    f"RetryPolicy {name} is not a number a float can hold",
                ) from None
            if not is_usable:
                raise ConfigurationError(
                    f"RetryPolicy {name} is {wait}; it must be zero or more "
                    f"seconds, and finite",
                )

    def should_retry(self, response: Response) -> bool:
        """Return whether this response is worth another attempt.

        Override to read an API's own signal, such as a header saying
        whether to retry. While `statuses` holds 429, `False` does not
        stop a `RateLimitError` read from another status; override
        `should_retry_error` too.
        """
        return response.status_code in self.statuses

    def should_retry_error(
        self,
        response: Response,
        error:    type[HTTPStatusError],
    ) -> bool:
        """Return whether a response raising `error` is worth repeating.

        `should_retry` is asked first. A status it declines is repeated
        where ``ERRORS`` reads it as a `RateLimitError`, unless the
        policy leaves 429 out of `statuses`.
        """
        if self.should_retry(response):
            return True
        if response.status_code == 429 or 429 not in self.statuses:
            return False
        return issubclass(error, RateLimitError)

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

        requested = None
        if response is not None:
            requested = response.retry_after
            if requested is None and self.reset_after is not None:
                requested = self.reset_after(response)
        if requested is not None:
            return max(0.0, requested) if requested <= self.max_delay else None

        # Capped, since a float cannot hold 2 ** 1024.
        doubled = 2 ** min(attempt - 1, 1000)
        # `uniform` cannot multiply a `Decimal` by a float.
        ceiling = float(min(self.max_delay, self.base_delay * doubled))
        return uniform(0, ceiling)
