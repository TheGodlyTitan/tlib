from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Rarity",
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
