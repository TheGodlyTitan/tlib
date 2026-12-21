from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Rarity",
    "RarityCode",
)


class Rarity(ScrydexEnum):
    """How rare a One Piece Card Game printing is, as the API names it."""

    COMMON      = "Common"
    SUPER_RARE  = "Super Rare"
    SECRET_RARE = "Secret Rare"
    LEADER      = "Leader"
    RARE        = "Rare"
    UNCOMMON    = "Uncommon"
    UNKNOWN     = "Unknown"
    PROMO       = "Promo"

    ERROR_EMPTY       = ""
    """The empty rarity the API serves for at least one card."""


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