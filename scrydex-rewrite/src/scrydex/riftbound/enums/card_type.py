from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "CardType",
)


class CardType(ScrydexEnum):
    """What kind of card a Riftbound card is."""

    BATTLEFIELD = "Battlefield"
    CHAMPION    = "Champion"
    LEGEND      = "Legend"
    SPELL       = "Spell"
    UNIT        = "Unit"
    RUNE        = "Rune"
    GEAR        = "Gear"