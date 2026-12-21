from __future__ import annotations

from pydantic import Field

from scrydex.lib import (
    GradingCompany,
    CardCondition,
    CurrencyCode,
    TrendPeriod,
    GradeValue,
    PriceType,
)

from .tcg import TCGModel
from .shared import SharedModel
from .price_trend import PriceTrend


__all__ = (
    "CardPrice",
)


class CardPrice[D: TCGModel](SharedModel):
    """One price quote for a card, raw or graded.

    Attributes
    ----------
    condition : `CardCondition` | `None`
        The condition quoted for. `None` on a graded price.
    grade : `GradeValue` | `None`
        The grade quoted for. `None` on a raw price.
    company : `GradingCompany` | `None`
        Who awarded the grade. `None` on a raw price.
    is_perfect : `bool`
        Whether the quote is for a perfect example of the grade.
    is_signed : `bool`
        Whether the quote is for a signed card.
    is_error : `bool`
        Whether the quote is for an error printing.
    type : `PriceType`
        Whether this is a raw or a graded price.
    low, mid, high, market : `float` | `None`
        The quote itself, in `currency`. `None` where the marketplace
        reported no figure.
    currency : `CurrencyCode`
        The currency the four figures are in.
    source_currency : `CurrencyCode`
        The currency the marketplace quoted before conversion.
    trends : `dict[TrendPeriod, PriceTrend]`
        How the market figure moved over each window, scoped to this
        price's own game. Empty where no trend was served.
    """

    condition:       CardCondition | None
    grade:           GradeValue | None
    company:         GradingCompany | None
    is_perfect:      bool
    is_signed:       bool
    is_error:        bool
    type:            PriceType
    low:             float | None
    mid:             float | None
    high:            float | None
    market:          float | None
    currency:        CurrencyCode
    source_currency: CurrencyCode
    trends:          dict[TrendPeriod, PriceTrend[D]] = Field(
        default_factory=dict,
    )
