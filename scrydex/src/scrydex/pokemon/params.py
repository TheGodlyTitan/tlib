"""The searchable parameters of every Pokemon resource.

One entry per field of the model each was written from, so a field
exists here where that model carries it and nowhere else, and a type
checker refuses a misspelled one before a credit is spent.
"""
from __future__ import annotations
from typing import TypedDict
from datetime import date, datetime

from scrydex.query import SearchTerm
from .enums import (
    RegulationMark,
    LanguageCode,
    ProductType,
    EnergyType,
    RarityCode,
    Supertype,
    Language,
    Subtype,
    Rarity,
)


__all__ = (
    "PokemonExpansionParams",
    "PokemonProductParams",
    "PokemonCardParams",
)


class PokemonCardParams(TypedDict, total=False):
    """Every field of `PokemonCard` a query may narrow on.

    ``total=False`` because a query names the few fields it filters by.
    Each entry takes the field's own value for an exact match, or a
    `SearchTerm` from `scrydex.query` for anything else.
    """

    id:                       str | SearchTerm
    name:                     str | SearchTerm
    supertype:                Supertype | SearchTerm
    subtypes:                 Subtype | SearchTerm
    types:                    EnergyType | SearchTerm
    hp:                       str | SearchTerm
    evolves_from:             str | SearchTerm
    abilities:                SearchTerm
    attacks:                  SearchTerm
    weaknesses:               SearchTerm
    resistances:              SearchTerm
    retreat_cost:             EnergyType | SearchTerm
    converted_retreat_cost:   int | SearchTerm
    rules:                    str | SearchTerm
    number:                   str | SearchTerm
    printed_number:           str | SearchTerm
    additional_numbers:       SearchTerm
    rarity:                   Rarity | SearchTerm
    rarity_code:              RarityCode | SearchTerm
    artist:                   str | SearchTerm
    national_pokedex_numbers: int | SearchTerm
    regulation_mark:          RegulationMark | SearchTerm
    legalities:               SearchTerm
    flavor_text:              str | SearchTerm
    images:                   SearchTerm
    expansion:                PokemonExpansionParams | SearchTerm
    language:                 Language | SearchTerm
    language_code:            LanguageCode | SearchTerm
    expansion_sort_order:     int | SearchTerm
    translation:              SearchTerm
    variants:                 SearchTerm
    fetched_at:               datetime | SearchTerm


class PokemonExpansionParams(TypedDict, total=False):
    """Every field of `PokemonExpansion` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:             str | SearchTerm
    name:           str | SearchTerm
    series:         str | SearchTerm
    code:           str | SearchTerm
    total:          int | SearchTerm
    printed_total:  int | SearchTerm
    language:       Language | SearchTerm
    language_code:  LanguageCode | SearchTerm
    release_date:   date | SearchTerm
    is_online_only: bool | SearchTerm
    logo:           str | SearchTerm
    symbol:         str | SearchTerm
    translation:    SearchTerm
    fetched_at:     datetime | SearchTerm


class PokemonProductParams(TypedDict, total=False):
    """Every field of `PokemonProduct` a query may narrow on.

    The same shape as the card params, and held to its model the same
    way.
    """

    id:                   str | SearchTerm
    name:                 str | SearchTerm
    type:                 ProductType | SearchTerm
    description:          str | SearchTerm
    images:               SearchTerm
    expansion:            PokemonExpansionParams | SearchTerm
    expansion_sort_order: int | SearchTerm
    variants:             SearchTerm
