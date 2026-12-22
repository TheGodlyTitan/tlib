from __future__ import annotations

from enum import StrEnum

__all__ = ("CardSupertype",)


class CardSupertype(StrEnum):
    """Three values, and the API spells the first one with an accent."""

    POKEMON = "Pokémon"
    ENERGY = "Energy"
    TRAINER = "Trainer"
