"""Keeps a client's spending under a number of credits."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from .errors import CreditBudgetError

if TYPE_CHECKING:
    from endpoint import Request, Response


__all__ = (
    "CreditBudget",
    "credit_cost",
)


def credit_cost(url: str) -> int:
    """Return the credits a successful request to `url` costs."""
    path = urlsplit(url).path
    if path.startswith("/account/"):
        return 0
    return 3 if path.rstrip("/").endswith("/price_history") else 1


class CreditBudget:
    """Refuses a request that would spend more than `limit` credits.

    A failed request is not billed, so only an answered one is counted.

    Examples
    --------
    .. code-block:: python

        budget = CreditBudget(500)
        client = Scrydex(
            key, team_id, on_request=budget.check, on_response=budget.record,
        )
    """

    # ponytail: requests in flight together each pass the check, so the
    # overshoot is bounded by the concurrency. Reserve on `check` if that
    # matters.
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.spent = 0

    @property
    def remaining(self) -> int:
        """Return the credits left to spend."""
        return self.limit - self.spent

    def check(self, request: Request) -> None:
        """Raise `CreditBudgetError` if `request` does not fit."""
        cost = credit_cost(request.url)
        if cost > self.remaining:
            raise CreditBudgetError(
                f"{request} costs {cost} credit(s) and {self.remaining} "
                f"of {self.limit} remain",
            )

    def record(self, response: Response) -> None:
        """Count what a successful response cost."""
        if response.is_success and response.request is not None:
            self.spent += credit_cost(response.request.url)
