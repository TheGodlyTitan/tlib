from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Rarity",
)


class Rarity(ScrydexEnum):
    """How rare a Magic: The Gathering printing is, as the API names it."""

    COMMON   = "Common"
    UNCOMMON = "Uncommon"
    RARE     = "Rare"
    MYTHIC   = "Mythic"
    SPECIAL  = "Special"
    BONUS    = "Bonus"