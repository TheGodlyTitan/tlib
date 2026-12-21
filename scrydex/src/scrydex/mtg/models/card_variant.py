from __future__ import annotations

from pydantic import Field

from scrydex.models import (
    CardMarketplace,
    CardImage,
    CardPrice,
    CardVariant,
)
from scrydex.mtg import Variant
from .base import MTGModel


__all__ = (
    "MTGCardVariant",
)


class MTGCardVariant(CardVariant[MTGModel, Variant]):
    """One printing variant of a Magic card, with its market data.

    The shared `CardVariant`, scoped to this game, with three of its
    lists defaulted. A real class rather than an alias for that reason
    alone; it is still a `CardVariant` and an `MTGModel`.

    Attributes
    ----------
    images, marketplaces, prices : `list`
        Each defaults to empty, where the sibling games require them.
    """

    images:         list[CardImage[MTGModel]] = Field(default_factory=list)
    marketplaces:   list[CardMarketplace[MTGModel]] = Field(
        default_factory=list,
    )
    prices:         list[CardPrice[MTGModel]] = Field(default_factory=list)
