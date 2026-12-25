from __future__ import annotations

from scrydex.pokemon import (
    EnergyType,
    Supertype,
    Subtype,
    Rarity,
)
from scrydex.lib import ListOrEmpty, StrList

from .expansion_translation import PokemonExpansionTranslation
from .card_modifier import PokemonCardModifier
from .card_ability import PokemonCardAbility
from .card_attack import PokemonCardAttack
from .base import PokemonModel


__all__ = (
    "PokemonCardTranslation",
)


class PokemonCardTranslation(PokemonModel):
    """One Pokemon TCG card's text in a second language."""

    name:           str
    supertype:      Supertype
    subtypes:       ListOrEmpty[Subtype]
    types:          ListOrEmpty[EnergyType]
    rules:          ListOrEmpty[str]
    abilities:      list[PokemonCardAbility]
    attacks:        list[PokemonCardAttack]
    weaknesses:     list[PokemonCardModifier]
    resistances:    list[PokemonCardModifier]
    retreat_cost:   ListOrEmpty[EnergyType]
    evolves_from:   StrList
    flavor_text:    str | None
    rarity:         Rarity | None
    expansion:      PokemonExpansionTranslation
