"""Holds the PokéAPI models: dataclasses, and `TypedDict` where loose.

Field names match the wire, so no alias is needed. Fields the API sends
and these leave out are dropped when a response is built.
"""
from __future__ import annotations
from typing import NotRequired, TypedDict
from dataclasses import dataclass


__all__ = (
    "PokemonAbility",
    "PokemonType",
    "PokemonStat",
    "Reference",
    "Sprites",
    "Ability",
    "Pokemon",
    "Species",
    "Effect",
    "Genus",
    "Move",
    "Page",
)


@dataclass
class Reference:
    """A pointer to another entity, resolved with `PokeAPI.resolve`."""

    name: str
    url:  str


@dataclass
class Page:
    """One page of a listing, holding references rather than entities."""

    count:    int
    results:  list[Reference]
    next:     str | None = None
    previous: str | None = None


class Sprites(TypedDict):
    """Image URLs by view. The API adds keys per game generation."""

    front_default: str | None
    front_female:  NotRequired[str | None]


@dataclass
class PokemonAbility:
    """One ability a Pokémon may have."""

    ability:   Reference
    is_hidden: bool
    slot:      int


@dataclass
class PokemonType:
    """One elemental type of a Pokémon."""

    slot: int
    type: Reference


@dataclass
class PokemonStat:
    """One base stat."""

    base_stat: int
    effort:    int
    stat:      Reference


@dataclass
class Pokemon:
    """One Pokémon. Height is in decimetres and weight in hectograms."""

    id:              int
    name:            str
    height:          int
    weight:          int
    species:         Reference
    sprites:         Sprites
    types:           list[PokemonType]
    stats:           list[PokemonStat]
    abilities:       list[PokemonAbility]
    base_experience: int | None = None


@dataclass
class Genus:
    """A species' category in one language."""

    genus:    str
    language: Reference


@dataclass
class Species:
    """One species. `evolves_from_species` is `None` at a line's start."""

    id:                   int
    name:                 str
    capture_rate:         int
    is_legendary:         bool
    genera:               list[Genus]
    evolves_from_species: Reference | None = None
    habitat:              Reference | None = None


@dataclass
class Effect:
    """What an ability does, in one language."""

    effect:       str
    short_effect: str
    language:     Reference


@dataclass
class Ability:
    """One ability."""

    id:             int
    name:           str
    effect_entries: list[Effect]


@dataclass
class Move:
    """One move. A status move has no `power`."""

    id:           int
    name:         str
    pp:           int
    type:         Reference
    damage_class: Reference
    power:        int | None = None
    accuracy:     int | None = None
