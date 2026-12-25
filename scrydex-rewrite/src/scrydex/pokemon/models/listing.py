from __future__ import annotations
from datetime import datetime
from uuid import UUID

from pydantic import HttpUrl

from scrydex.lib import (
    GradingCompany,
    CurrencyCode,
    GradeValue,
)
from scrydex.pokemon import ListingSource, Variant
from .base import PokemonModel
from scrydex.models import ListingEntity
from scrydex.lib import ApiDate


__all__ = (
    "PokemonListing",
)


class PokemonListing(ListingEntity, PokemonModel):
    """One completed sale of a Pokemon TCG card on a marketplace.

    Attributes
    ----------
    price : `float`
        What the card sold for, in `currency`.
    fetched_at : `datetime`
        When the listing was read from the API. Added by the SDK.
    """

    id:         UUID | str
    source:     ListingSource
    card_id:    str
    title:      str
    variant:    Variant
    company:    GradingCompany | None
    grade:      GradeValue | None
    is_perfect: bool
    is_error:   bool
    is_signed:  bool
    url:        HttpUrl
    price:      float
    currency:   CurrencyCode
    sold_at:    ApiDate
    fetched_at: datetime
