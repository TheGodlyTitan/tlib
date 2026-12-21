from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Rarity",
    "RarityCode",
)


class Rarity(ScrydexEnum):
    """How rare a Gundam Card Game printing is, as the API names it."""

    PROMO       = "Promo"
    COMMON      = "Common"
    UNCOMMON    = "Uncommon"
    RARE        = "Rare"
    LEGEND_RARE = "Legend Rare"

    # The three link rarities below are named by the API's own
    # rarity codes and never served as rarity values.
    UNKNOWN         = "Unknown"
    """Served for every card whose `RarityCode` is LKC, LKU or
    LKR."""
    LINK_COMMON     = "Link Common"
    """Expected for `RarityCode.LINK_COMMON`; never served."""
    LINK_UNCOMMON   = "Link Uncommon"
    """Expected for `RarityCode.LINK_UNCOMMON`; never served."""
    LINK_RARE       = "Link Rare"
    """Expected for `RarityCode.LINK_RARE`; never served."""


class RarityCode(ScrydexEnum):
    """The short code the API pairs with a Gundam Card Game rarity."""

    PROMO         = "P"
    COMMON        = "C"
    UNCOMMON      = "U"
    RARE          = "R"
    LEGEND_RARE   = "LR"
    LINK_COMMON   = "LKC"
    LINK_UNCOMMON = "LKU"
    LINK_RARE     = "LKR"