"""The account's credit usage, as the usage endpoint reports it."""
from __future__ import annotations
import datetime as dt

from scrydex.models import ScrydexModel

from .plan import Plan


__all__ = (
    "DailyUsage",
    "AccountUsage",
)


class DailyUsage(ScrydexModel):
    """One day of the billing period, including days with no spend.

    Attributes
    ----------
    date : `date`
        The day this reading covers.
    credits_consumed : `int`
        Credits spent that day.
    """

    date:             dt.date
    credits_consumed: int


class AccountUsage(ScrydexModel):
    """Credit consumption for the current billing period.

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
    period_start:             dt.datetime
    period_end:               dt.datetime
    daily_usage:              list[DailyUsage]

    @property
    def monthly_credits(self) -> int:
        """Return the included monthly credits inferred from this reading.

        Overage credits are spent beyond the allowance, so they come off
        the consumed figure before what is left is added to what remains.
        """
        return (
            self.total_credits_consumed - self.overage_credits_consumed
            + self.credits_remaining
        )

    @property
    def plan(self) -> Plan | None:
        """Return the plan for this allowance, or `None` if unrecognised."""
        return Plan.from_credits(self.monthly_credits)
