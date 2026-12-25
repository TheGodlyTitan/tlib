"""The searchable parameters of every Gundam resource.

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
    RarityCode,
    CardType,
    Language,
    Rarity,
    Color,
    Trait,
    Zone,
)


__all__ = (
    "GundamExpansionParams",
    "GundamCardParams",
)


class GundamCardParams(TypedDict, total=False):
    """Every field of `GundamCard` a query may narrow on.

    ``total=False`` because a query names the few fields it filters by.
    Each entry takes the field's own value for an exact match, or a
    `SearchTerm` from `scrydex.query` for anything else.
    """

    id:                   str | SearchTerm
    name:                 str | SearchTerm
    type:                 CardType | SearchTerm
    number:               str | SearchTerm
    printed_number:       str | SearchTerm
    rarity_code:          RarityCode | SearchTerm
    rarity:               Rarity | SearchTerm
    block:                str | SearchTerm
    level:                str | SearchTerm
    cost:                 str | SearchTerm
    converted_cost:       int | SearchTerm
    colors:               Color | SearchTerm
    effects:              SearchTerm
    rules:                str | SearchTerm
    zones:                Zone | SearchTerm
    traits:               Trait | SearchTerm
    link:                 str | SearchTerm
    attack_points:        str | SearchTerm
    hit_points:           str | SearchTerm
    release_date:         date | SearchTerm
    source_title:         str | SearchTerm
    origin:               str | SearchTerm
    images:               SearchTerm
    expansion:            GundamExpansionParams | SearchTerm
    language:             Language | SearchTerm
    language_code:        LanguageCode | SearchTerm
    expansion_sort_order: int | SearchTerm
    printings:            str | SearchTerm
    variants:             SearchTerm
    fetched_at:           datetime | SearchTerm


class GundamExpansionParams(TypedDict, total=False):
    """Every field of `GundamExpansion` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:            str | SearchTerm
    name:          str | SearchTerm
    code:          str | SearchTerm
    type:          ExpansionType | SearchTerm
    total:         int | SearchTerm
    release_date:  date | SearchTerm
    logo:          str | SearchTerm
    symbol:        str | SearchTerm
    language:      Language | SearchTerm
    language_code: LanguageCode | SearchTerm
    fetched_at:    datetime | SearchTerm
