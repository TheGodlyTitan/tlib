from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Attribute",
)


class Attribute(ScrydexEnum):
    """The attack attribute a One Piece Card Game card carries."""

    WILDCARD       = "?"
    SPECIAL        = "Special"
    WISDOM         = "Wisdom"
    STRIKE         = "Strike"
    RANGED         = "Ranged"
    SLASH          = "Slash"
    STRIKE_SPECIAL = "Strike/Special"
    STRIKE_WISDOM  = "Strike/Wisdom"
    STRIKE_RANGED  = "Strike/Ranged"
    SLASH_STRIKE   = "Slash/Strike"
    SLASH_WISDOM   = "Slash/Wisdom"
    SLASH_SPECIAL  = "Slash/Special"
    SLASH_RANGED   = "Slash/Ranged"
    SPECIAL_WISDOM = "Special/Wisdom"

    # Spellings the API also serves for an attribute already
    # above: a full-width question mark, a lowercase name, and a
    # spaced separator.
    ERROR_WILDCARD_FULLWIDTH = "？"
    ERROR_SLASH_LOWER        = "slash"
    ERROR_SLASH_WISDOM       = "Slash / Wisdom"