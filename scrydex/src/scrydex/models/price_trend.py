from __future__ import annotations

from .tcg import TCGModel
from .shared import SharedModel


__all__ = (
    "PriceTrend",
)


class PriceTrend[D: TCGModel](SharedModel):
    """How a card's market price moved over one window.

    Attributes
    ----------
    price_change : `float`
        The move, in the price's own currency.
    percent_change : `float`
        The same move as a percentage of the earlier price.
    """

    price_change:   float
    percent_change: float
