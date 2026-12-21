from __future__ import annotations

from scrydex.pokemon import EnergyType
from .base import PokemonModel


__all__ = (
    "PokemonCardModifier",
)


class PokemonCardModifier(PokemonModel):
    """One weakness or resistance printed on a Pokemon TCG card."""

    type:   EnergyType
    value:  str