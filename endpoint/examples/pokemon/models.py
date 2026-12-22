"""Holds the PokéAPI models: dataclasses, and `TypedDict` where loose.

Field names match the wire, so no alias is needed. Fields the API sends
and these leave out are dropped when a response is built.
"""
from __future__ import annotations
from typing import Any, NotRequired, TypedDict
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
class Reference[EntityT]:
    """A pointer to another entity, resolved with `PokeAPI.resolve`.

    One to an entity with no model here is a ``Reference[Any]``, which
    resolves to plain data.
    """

    name: str
    url:  str


@dataclass
class Page[EntityT]:
    """One page of a listing, holding references rather than entities."""

    count:    int
    results:  list[Reference[EntityT]]
    next:     str | None = None
    previous: str | None = None

    @property
    def items(self) -> list[Reference[EntityT]]:
        """Return this page's items, for ``.items()`` to walk."""
        return self.results


class Sprites(TypedDict):
    """Image URLs by view. The API adds keys per game generation."""

    front_default: str | None
    front_female:  NotRequired[str | None]


@dataclass
class PokemonAbility:
    """One ability a Pokémon may have."""

    ability:   Reference[Ability]
    is_hidden: bool
    slot:      int


@dataclass
class PokemonType:
    """One elemental type of a Pokémon."""

    slot: int
    type: Reference[Any]


@dataclass
class PokemonStat:
    """One base stat."""

    base_stat: int
    effort:    int
    stat:      Reference[Any]


@dataclass
class Pokemon:
    """One Pokémon. Height is in decimetres and weight in hectograms."""

    id:              int
    name:            str
    height:          int
    weight:          int
    species:         Reference[Species]
    sprites:         Sprites
    types:           list[PokemonType]
    stats:           list[PokemonStat]
    abilities:       list[PokemonAbility]
    base_experience: int | None = None


@dataclass
class Genus:
    """A species' category in one language."""

    genus:    str
    language: Reference[Any]


@dataclass
class Species:
    """One species. `evolves_from_species` is `None` at a line's start."""

    id:                   int
    name:                 str
    capture_rate:         int
    is_legendary:         bool
    genera:               list[Genus]
    evolves_from_species: Reference[Species] | None = None
    habitat:              Reference[Any] | None = None


@dataclass
class Effect:
    """What an ability does, in one language."""

    effect:       str
    short_effect: str
    language:     Reference[Any]


@dataclass
class Ability:
    """One ability."""

    id:             int
    name:           str
    effect_entries: list[Effect]


@dataclass
class Move:
    """One move. A status move has no `power`, and a shadow move no `pp`."""

    id:           int
    name:         str
    type:         Reference[Any]
    damage_class: Reference[Any]
    power:        int | None = None
    accuracy:     int | None = None
    pp:           int | None = None
