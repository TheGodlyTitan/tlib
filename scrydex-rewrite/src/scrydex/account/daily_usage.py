from __future__ import annotations
import datetime as dt

from scrydex.models import ScrydexModel


__all__ = (
    "DailyUsage",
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
