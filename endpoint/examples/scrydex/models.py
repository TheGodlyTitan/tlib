"""Holds the models the Scrydex sketch decodes into.

Trimmed: the real SDK's models carry far more, and reproducing them would
say nothing about Endpoint. Each field here exists because an operation in
``client.py`` returns it.

The parent repository's API endpoint reference records the real API
surface these are read from.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


__all__ = (
    "PriceHistoryPoint",
    "SealedProduct",
    "ExpansionPage",
    "Expansion",
    "CardPage",
    "Listing",
    "Usage",
    "Page",
    "Card",
)


class Page[ItemT](BaseModel):
    """One page of a Scrydex collection.

    The API echoes the request's paging parameters back in the body, so a
    caller can tell what it received rather than what it asked for. The
    API ignores an invalid parameter rather than rejecting it.

    Attributes
    ----------
    page : `int`
        Which page this is, counting from 1.
    page_size : `int`
        How many records a full page holds. The API's documented maximum
        is also its default, 100.
    count : `int`
        Records on this page.
    total_count : `int`
        Records in the whole collection.
    """

    page:        int
    page_size:   int
    count:       int
    total_count: int
    data:        list[ItemT]

    @property
    def has_more(self) -> bool:
        """Return whether a further page exists."""
        return self.page * self.page_size < self.total_count

    @property
    def next_page(self) -> int | None:
        """Return the next page number, or `None` on the last page."""
        return self.page + 1 if self.has_more else None

    def __len__(self) -> int:
        return len(self.data)


class Card(BaseModel):
    """One card, in whichever game's namespace served it.

    Attributes
    ----------
    expansion_id : `str` | `None`
        The expansion this printing belongs to. `None` where the game's
        API does not return it on a card.
    """

    id:           str
    name:         str
    expansion_id: str | None = Field(default=None, alias="expansion")
    number:       str | None = None
    rarity:       str | None = None
    language:     str | None = None


class Expansion(BaseModel):
    """One expansion, set or release."""

    id:           str
    name:         str
    code:         str | None = None
    total:        int | None = None
    release_date: str | None = None


class SealedProduct(BaseModel):
    """One sealed product, for the games whose API serves them."""

    id:           str
    name:         str
    expansion_id: str | None = None


class Listing(BaseModel):
    """One marketplace listing for a card or product.

    Attributes
    ----------
    price : `float` | `None`
        The asking price in `currency`. `None` where the marketplace
        reported no figure.
    """

    id:          str
    marketplace: str
    condition:   str | None = None
    price:       float | None = None
    currency:    str = "USD"


class PriceHistoryPoint(BaseModel):
    """One dated price observation.

    Attributes
    ----------
    date : `str`
        The observation date, ISO 8601.
    """

    date:     str
    price:    float | None = None
    currency: str = "USD"


class Usage(BaseModel):
    """The account's credit consumption for the current billing period.

    Attributes
    ----------
    credits_remaining : `int`
        Credits left in the period. Reading this endpoint costs none,
        which is what makes enforcement possible.
    """

    total_credits_consumed:   int
    overage_credits_consumed: int
    credits_remaining:        int
    period_start:             str
    period_end:               str


type CardPage      = Page[Card]
"""One page of cards."""

type ExpansionPage = Page[Expansion]
"""One page of expansions."""
