from __future__ import annotations
from typing import Any
from datetime import datetime

from scrydex.pokemon import ListingSort
from .listing import PokemonListing
from .base import PokemonModel


__all__ = (
    "ListingSnapshot",
)


class ListingSnapshot(PokemonModel):
    """The top listings of one card under one sort order, as one row.

    A snapshot is replaced whole on every write, so the listings in it
    were always bought together. The module docstring of
    `scrydex.pokemon.listings` records why listings are stored this way.

    Attributes
    ----------
    params : `dict[str, Any]`
        The query the snapshot was bought with, sort and size included,
        so a refresh can replay it rather than guess at it.
    data : `list[PokemonListing]`
        The listings, in the rank order the API returned them.
    updated_at : `datetime`
        When the whole of `data` was bought, in UTC.
    """

    card_id:    str
    sort:       ListingSort
    params:     dict[str, Any]
    data:       list[PokemonListing]
    updated_at: datetime
