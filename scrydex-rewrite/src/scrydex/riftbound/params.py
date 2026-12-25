"""The searchable parameters of every Riftbound resource.

One entry per field of the model each was written from, so a field
exists here where that model carries it and nowhere else, and a type
checker refuses a misspelled one before a credit is spent.
"""
from __future__ import annotations
from typing import TypedDict

import datetime as dt

from scrydex.query import SearchTerm
from .enums import (
    ExpansionType,
    LanguageCode,
    Supertype,
    CardType,
    Language,
    Subtype,
    Domain,
    Rarity,
)


__all__ = (
    "RiftboundExpansionParams",
    "RiftboundCardParams",
)


class RiftboundCardParams(TypedDict, total=False):
    """Every field of `RiftboundCard` a query may narrow on.

    ``total=False`` because a query names the few fields it filters by.
    Each entry takes the field's own value for an exact match, or a
    `SearchTerm` from `scrydex.query` for anything else.
    """

    id:                   str | SearchTerm
    name:                 str | SearchTerm
    number:               str | SearchTerm
    printed_number:       str | SearchTerm
    energy:               int | SearchTerm
    might:                int | SearchTerm
    power:                int | SearchTerm
    might_bonus:          int | SearchTerm
    domain:               Domain | SearchTerm
    domains:              Domain | SearchTerm
    supertypes:           Supertype | SearchTerm
    type:                 CardType | SearchTerm
    subtypes:             Subtype | SearchTerm
    artist:               str | SearchTerm
    rarity:               Rarity | SearchTerm
    rules:                str | SearchTerm
    effect:               str | SearchTerm
    flavor_text:          str | SearchTerm
    release_date:         dt.date | SearchTerm
    origin:               str | SearchTerm
    images:               SearchTerm
    expansion:            RiftboundExpansionParams | SearchTerm
    language:             Language | SearchTerm
    language_name:        Language | SearchTerm
    language_code:        LanguageCode | SearchTerm
    expansion_sort_order: int | SearchTerm
    variants:             SearchTerm
    fetched_at:           dt.datetime | SearchTerm


class RiftboundExpansionParams(TypedDict, total=False):
    """Every field of `RiftboundExpansion` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:            str | SearchTerm
    name:          str | SearchTerm
    type:          ExpansionType | SearchTerm
    code:          str | SearchTerm
    total:         int | SearchTerm
    printed_total: int | SearchTerm
    release_date:  dt.date | SearchTerm
    logo:          str | SearchTerm
    language:      Language | SearchTerm
    language_code: LanguageCode | SearchTerm
    fetched_at:    dt.datetime | SearchTerm
