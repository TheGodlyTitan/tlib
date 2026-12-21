from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from datetime import datetime
    from lib.types import (
        PlayerID,
        PrintID,
        CardID,
        CopyID,
    )


__all__ = (
    "DrawEntry",
)


@dataclass(frozen=True, slots=True)
class DrawEntry:
    """
    One `draw_history` row, built the moment a draw was committed.

    Field names are that table's column names, so a flush splats an entry
    straight into the row it becomes.

    Attributes
    ----------
    player_id : `PlayerID`
        Who drew.
    print_id : `PrintID`
        The print that was drawn.
    card_id : `CardID`
        The card that print belongs to.
    copy_id : `CopyID`
        The copy the draw created.
    pool_id : `str`
        The pool the print came from.
    odds : `float` | `None`
        The print's odds in that pool at roll time.
    was_pity : `bool` | `None`
        Whether the pity pool produced this draw.
    drawn_at : `datetime`
        When the draw happened, timezone-aware. Captured here rather than
        left to the column's server default, which would date a whole
        batch to whenever the flush ran.
    """

    player_id: PlayerID
    print_id:  PrintID
    card_id:   CardID
    copy_id:   CopyID
    pool_id:   str
    odds:      float | None
    was_pity:  bool | None
    drawn_at:  datetime
