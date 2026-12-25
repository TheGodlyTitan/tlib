"""The searchable parameters of every One Piece resource.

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
    ProductType,
    RarityCode,
    Attribute,
    CardType,
    Language,
    Subtype,
    Rarity,
    Color,
    Tag,
)


__all__ = (
    "OnePieceExpansionParams",
    "OnePieceProductParams",
    "OnePieceCardParams",
)


class OnePieceCardParams(TypedDict, total=False):
    """Every field of `OnePieceCard` a query may narrow on.

    ``total=False`` because a query names the few fields it filters by.
    Each entry takes the field's own value for an exact match, or a
    `SearchTerm` from `scrydex.query` for anything else.
    """

    id:                   str | SearchTerm
    name:                 str | SearchTerm
    number:               str | SearchTerm
    printed_number:       str | SearchTerm
    cost:                 str | SearchTerm
    power:                str | SearchTerm
    life:                 str | SearchTerm
    counter:              str | SearchTerm
    attribute:            Attribute | SearchTerm
    type:                 CardType | SearchTerm
    colors:               Color | SearchTerm
    subtypes:             Subtype | SearchTerm
    printings:            str | SearchTerm
    tags:                 Tag | SearchTerm
    rarity:               Rarity | SearchTerm
    rarity_code:          RarityCode | SearchTerm
    rules:                str | SearchTerm
    images:               SearchTerm
    expansion:            OnePieceExpansionParams | SearchTerm
    language:             Language | SearchTerm
    language_code:        LanguageCode | SearchTerm
    expansion_sort_order: int | SearchTerm
    variants:             SearchTerm
    fetched_at:           datetime | SearchTerm


class OnePieceExpansionParams(TypedDict, total=False):
    """Every field of `OnePieceExpansion` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:                    str | SearchTerm
    name:                  str | SearchTerm
    type:                  ExpansionType | SearchTerm
    total:                 int | SearchTerm
    printed_total:         int | SearchTerm
    total_unique_variants: int | SearchTerm
    release_date:          date | SearchTerm
    logo:                  str | SearchTerm
    language:              Language | SearchTerm
    language_code:         LanguageCode | SearchTerm
    fetched_at:            datetime | SearchTerm


class OnePieceProductParams(TypedDict, total=False):
    """Every field of `OnePieceProduct` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:                   str | SearchTerm
    name:                 str | SearchTerm
    type:                 ProductType | SearchTerm
    description:          str | SearchTerm
    images:               SearchTerm
    expansion:            OnePieceExpansionParams | SearchTerm
    expansion_sort_order: int | SearchTerm
    variants:             SearchTerm
