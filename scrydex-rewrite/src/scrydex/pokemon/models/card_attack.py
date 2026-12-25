from __future__ import annotations

from scrydex.pokemon import EnergyType
from .base import PokemonModel


__all__ = (
    "PokemonCardAttack",
)


class PokemonCardAttack(PokemonModel):
    """One attack printed on a Pokemon TCG card."""

    cost:                   list[EnergyType]
    converted_energy_cost:  int | None
    name:                   str | None
    text:                   str | None
    damage:                 str | None
