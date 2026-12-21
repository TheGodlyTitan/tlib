from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Rarity",
)


class Rarity(ScrydexEnum):
    """How rare a Disney Lorcana printing is, as the API names it."""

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