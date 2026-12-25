from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "RarityCode",
)


class RarityCode(ScrydexEnum):
    """The short code the API pairs with a One Piece Card Game rarity."""

    COMMON        = "C"
    SUPER_RARE    = "SR"
    SECRET_RARE   = "SEC"
    LEADER        = "L"
    RARE          = "R"
    UNCOMMON      = "UC"
    TREASURE_RARE = "TR"
    PROMO         = "P"