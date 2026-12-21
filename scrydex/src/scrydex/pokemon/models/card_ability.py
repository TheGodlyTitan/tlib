from __future__ import annotations

from .base import PokemonModel


__all__ = (
    "PokemonCardAbility",
)


class PokemonCardAbility(PokemonModel):
    """One ability printed on a Pokemon TCG card."""

    name: str | None
    text: str | None
    type: str | None