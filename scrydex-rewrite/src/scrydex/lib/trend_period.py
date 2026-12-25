from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "TrendPeriod",
)


class TrendPeriod(ScrydexEnum):
    """The window a price trend is measured over."""

    ONE_DAY      = "days_1"
    ONE_WEEK     = "days_7"
    TWO_WEEKS    = "days_14"
    ONE_MONTH    = "days_30"
    THREE_MONTHS = "days_90"
    SIX_MONTHS   = "days_180"
