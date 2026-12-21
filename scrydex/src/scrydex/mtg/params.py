"""The searchable parameters of every Magic: The Gathering resource.

One entry per field of the model each was written from, so a field
exists here where that model carries it and nowhere else, and a type
checker refuses a misspelled one before a credit is spent.
"""
from __future__ import annotations
from typing import TypedDict
from datetime import date, datetime

from scrydex.query import SearchTerm
from .enums import (
    ExpansionType,
    LanguageCode,
    Supertype,
    CardType,
    Language,
    Keyword,
    Layout,
    Rarity,
    Color,
)


__all__ = (
    "MTGExpansionParams",
    "MTGCardParams",
)


class MTGCardParams(TypedDict, total=False):
    """Every field of `MTGCard` a query may narrow on.

    ``total=False`` because a query names the few fields it filters by.
    Each entry takes the field's own value for an exact match, or a
    `SearchTerm` from `scrydex.query` for anything else.
    """

    id:                   str | SearchTerm
    name:                 str | SearchTerm
    supertypes:           Supertype | SearchTerm
    subtypes:             str | SearchTerm
    types:                CardType | SearchTerm
    type:                 str | SearchTerm
    number:               str | SearchTerm
    color_identity:       Color | SearchTerm
    colors:               Color | SearchTerm
    mana_cost:            str | SearchTerm
    mana_value:           int | SearchTerm
    power:                str | SearchTerm
    toughness:            str | SearchTerm
    rules:                str | SearchTerm
    rarity:               Rarity | SearchTerm
    artist:               str | SearchTerm
    keywords:             Keyword | SearchTerm
    layout:               Layout | SearchTerm
    faces:                SearchTerm
    images:               SearchTerm
    variants:             SearchTerm
    rulings:              SearchTerm
    expansion:            MTGExpansionParams | SearchTerm
    language:             Language | SearchTerm
    language_code:        LanguageCode | SearchTerm
    expansion_sort_order: int | SearchTerm
    fetched_at:           datetime | SearchTerm


class MTGExpansionParams(TypedDict, total=False):
    """Every field of `MTGExpansion` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:             str | SearchTerm
    name:           str | SearchTerm
    code:           str | SearchTerm
    type:           ExpansionType | SearchTerm
    block:          str | SearchTerm
    total:          int | SearchTerm
    release_date:   date | SearchTerm
    is_foil_only:   bool | SearchTerm
    is_online_only: bool | SearchTerm
    logo:           str | SearchTerm
    symbol:         str | SearchTerm
    fetched_at:     datetime | SearchTerm
