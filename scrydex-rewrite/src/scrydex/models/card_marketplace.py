from __future__ import annotations

from pydantic import HttpUrl

from scrydex.lib import Marketplace

from .tcg import TCGModel
from .shared import SharedModel


__all__ = (
    "CardMarketplace",
)


class CardMarketplace[D: TCGModel](SharedModel):
    """Where a card can be bought, as one marketplace lists it.

    Attributes
    ----------
    product_id : `str`
        The marketplace's own identifier for the card.
    purchase_url : `HttpUrl`
        The page the card is sold on.
    """

    name:         Marketplace
    product_id:   str
    purchase_url: HttpUrl
