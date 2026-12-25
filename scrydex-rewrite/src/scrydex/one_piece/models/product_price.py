from __future__ import annotations

from pydantic import Field

from scrydex.lib import (
    CurrencyCode,
    TrendPeriod,
    PriceType,
)
from scrydex.models import PriceTrend
from scrydex.one_piece import ProductCondition
from .base import OnePieceModel


__all__ = (
    "OnePieceProductPrice",
)


class OnePieceProductPrice(OnePieceModel):
    """One price quote for a One Piece sealed product.

    Attributes
    ----------
    low, mid, high, market : `float` | `None`
        The quote itself, in `currency`. `None` where the marketplace
        reported no figure.
    trends : `dict[TrendPeriod, PriceTrend]`
        How the market figure moved over each window. Empty where no
        trend was served.
    """

    condition:  ProductCondition
    is_perfect: bool
    is_signed:  bool
    is_error:   bool
    type:       PriceType
    low:        float | None = None
    mid:        float | None = None
    high:       float | None = None
    market:     float | None = None
    currency:   CurrencyCode
    trends:     dict[TrendPeriod, PriceTrend[OnePieceModel]] = Field(
        default_factory=dict,
    )
