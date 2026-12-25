from __future__ import annotations

from .base import PokemonModel


__all__ = (
    "PokemonExpansionTranslation",
)


class PokemonExpansionTranslation(PokemonModel):
    """One Pokemon TCG expansion's name in a second language."""

    name: str
