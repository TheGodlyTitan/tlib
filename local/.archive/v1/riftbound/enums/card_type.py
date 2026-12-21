from __future__ import annotations
from enum import StrEnum


__all__ = (
    "CardType",
)


class CardType(StrEnum):
    
    BATTLEFIELD = "Battlefield"
    CHAMPION    = "Champion"
    LEGEND      = "Legend"
    SPELL       = "Spell"
    UNIT        = "Unit"
    RUNE        = "Rune"
    GEAR        = "Gear"
    