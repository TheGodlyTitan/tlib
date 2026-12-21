"""The account's credit usage, as the usage endpoint reports it."""
from __future__ import annotations
from datetime import datetime, date

from scrydex.lib import ScrydexModel

from .plan import AccountPlan


__all__ = (
    "USAGE_API_PATH",
    "DailyUsage",
    "AccountUsage",
)


USAGE_API_PATH = "/account/v1/usage"
"""The path of the account usage endpoint."""


class DailyUsage(ScrydexModel):
    """
    One day of the billing period, including days with no spend.

    Attributes
    ----------
    date : `date`
        The day this reading covers.
    credits_consumed : `int`
        Credits spent that day.
    """

    date:             date
    credits_consumed: int


class AccountUsage(ScrydexModel):
    """
    Credit consumption for the current billing period.

    The period is anchored to the account rather than to the calendar,
    so a reset is `period_start` changing and not a month turning over.

    The figures are a floor on what has been spent and never a ceiling,
    because the endpoint lags the present; ``docs/usage.md`` records by
    how much.

    Attributes
    ----------
    total_credits_consumed : `int`
        Credits spent this period, allowance and overage together.
    overage_credits_consumed : `int`
        Credits spent this period beyond the plan's allowance.
    credits_remaining : `int`
        Credits left in the plan's allowance this period.
    period_start : `datetime`
        When the current billing period began.
    period_end : `datetime`
        When the current billing period ends.
    daily_usage : `list[DailyUsage]`
        One reading per day of the period, oldest first.
    """

    total_credits_consumed:   int
    overage_credits_consumed: int
    credits_remaining:        int
    period_start:             datetime
    period_end:               datetime
    daily_usage:              list[DailyUsage]

    @property
    def monthly_credits(self) -> int:
        """Return the plan's included allowance in credits, as this
        reading implies it.

        Overage credits are spent beyond the allowance, so they come off
        the consumed figure before what is left is added to what remains.
        """
        return (
            self.total_credits_consumed - self.overage_credits_consumed
            + self.credits_remaining
        )

    @property
    def plan(self) -> AccountPlan | None:
        """The plan this allowance identifies, or `None` if unrecognised."""
        return AccountPlan.from_credits(self.monthly_credits)
