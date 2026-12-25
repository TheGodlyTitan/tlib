from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "RarityCode",
)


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