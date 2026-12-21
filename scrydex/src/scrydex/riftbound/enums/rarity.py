from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Rarity",
)


class Rarity(ScrydexEnum):
    """How rare a Riftbound printing is, as the API names it."""

    COMMON   = "Common"
    UNCOMMON = "Uncommon"
    RARE     = "Rare"
    EPIC     = "Epic"
    SHOWCASE = "Showcase"