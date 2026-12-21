from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "CardType",
)


class CardType(ScrydexEnum):
    """What kind of card a One Piece Card Game card is."""

    CHARACTER                 = "Character"
    EVENT                     = "Event"
    LEADER                    = "Leader"
    DON                       = "DON!!"
    STAGE                     = "Stage"
    SUPERNOVAS_STRAW_HAT_CREW = "Supernovas/Straw Hat Crew"