from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "CardType",
)


class CardType(ScrydexEnum):
    """What kind of card a Gundam Card Game card is."""

    UNIT        = "UNIT"
    PILOT       = "PILOT"
    COMMAND     = "COMMAND"
    RESOURCE    = "RESOURCE"
    BASE        = "BASE"
    UNIT_TOKEN  = "UNIT TOKEN"
    EX_BASE     = "EX BASE"
    EX_RESOURCE = "EX RESOURCE"
