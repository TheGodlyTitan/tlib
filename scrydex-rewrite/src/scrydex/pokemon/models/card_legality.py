from __future__ import annotations

from scrydex.pokemon import LegalityFormat, LegalityStatus
from .base import PokemonModel


__all__ = (
    "PokemonCardLegality",
)


class PokemonCardLegality(PokemonModel):
    """Whether a Pokemon TCG card is legal in one format."""

    format: LegalityFormat
    status: LegalityStatus