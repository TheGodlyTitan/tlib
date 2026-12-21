from __future__ import annotations

from .base import PokemonModel


__all__ = (
    "PokemonCardAdditionalNumber",
)


class PokemonCardAdditionalNumber(PokemonModel):
    """A second collector number a Pokemon TCG card carries."""

    name:           str
    number:         str
    printed_number: str | None = None
