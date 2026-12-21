from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Rarity",
)


class Rarity(StrEnum):
    
    COMMON      = "Common"
    UNCOMMON    = "Uncommon"
    RARE        = "Rare"
    MYTHIC      = "Mythic"