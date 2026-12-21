from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from random import uniform

from endpoint.errors import ConfigurationError

if TYPE_CHECKING:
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
