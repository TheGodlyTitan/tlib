from __future__ import annotations

from pydantic import Field

from scrydex.lib import (
    CurrencyCode,
    TrendPeriod,
    PriceType,
)
from scrydex.pokemon import ProductCondition
from scrydex.models import PriceTrend
from .base import PokemonModel


__all__ = (
    "PokemonProductPrice",
)


class PokemonProductPrice(PokemonModel):
    """One price quote for a Pokemon TCG sealed product.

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
    trends:     dict[TrendPeriod, PriceTrend[PokemonModel]] = Field(
        default_factory=dict,
    )
