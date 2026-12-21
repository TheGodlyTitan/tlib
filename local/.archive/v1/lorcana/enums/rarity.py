from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Rarity",
)


class Rarity(StrEnum):
    
    COMMON     = "Common"
    UNCOMMON   = "Uncommon"
    RARE       = "Rare"
    EPIC       = "Epic"
    ENCHANTED  = "Enchanted"
    SPECIAL    = "Special"
    PROMO      = "Promo"
    SUPER_RARE = "Super Rare"
    LEGENDARY  = "Legendary"
    ICONIC     = "Iconic"