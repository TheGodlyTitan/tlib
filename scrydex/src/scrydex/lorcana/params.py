"""The searchable parameters of every Lorcana resource.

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
    Language,
    InkType,
    Subtype,
    Rarity,
)


__all__ = (
    "LorcanaExpansionParams",
    "LorcanaCardParams",
)


class LorcanaCardParams(TypedDict, total=False):
    """Every field of `LorcanaCard` a query may narrow on.

    ``total=False`` because a query names the few fields it filters by.
    Each entry takes the field's own value for an exact match, or a
    `SearchTerm` from `scrydex.query` for anything else.
    """

    id:                   str | SearchTerm
    name:                 str | SearchTerm
    version:              str | SearchTerm
    number:               str | SearchTerm
    printed_number:       str | SearchTerm
    ink_types:            InkType | SearchTerm
    supertype:            Supertype | SearchTerm
    subtypes:             Subtype | SearchTerm
    rarity:               Rarity | SearchTerm
    cost:                 str | SearchTerm
    strength:             str | SearchTerm
    willpower:            str | SearchTerm
    lore_value:           str | SearchTerm
    keywords:             SearchTerm
    abilities:            SearchTerm
    rules:                SearchTerm
    source:               str | SearchTerm
    flavor_text:          str | SearchTerm
    artists:              str | SearchTerm
    legalities:           SearchTerm
    release_date:         date | SearchTerm
    images:               SearchTerm
    expansion:            LorcanaExpansionParams | SearchTerm
    language:             Language | SearchTerm
    language_code:        LanguageCode | SearchTerm
    expansion_sort_order: int | SearchTerm
    variants:             SearchTerm
    fetched_at:           datetime | SearchTerm


class LorcanaExpansionParams(TypedDict, total=False):
    """Every field of `LorcanaExpansion` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:            str | SearchTerm
    name:          str | SearchTerm
    type:          ExpansionType | SearchTerm
    code:          str | SearchTerm
    total:         int | SearchTerm
    printed_total: int | SearchTerm
    release_date:  date | SearchTerm
    language:      Language | SearchTerm
    language_code: LanguageCode | SearchTerm
    logo:          str | SearchTerm
    fetched_at:    datetime | SearchTerm
