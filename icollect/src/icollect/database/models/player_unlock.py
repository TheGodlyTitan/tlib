from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    ForeignKey,
)
from sqlalchemy.orm import (
    mapped_column,
    relationship,
    Mapped,
)

from lib.enums import Unlock

from .declarative import Base
from .mixins import TimestampMixin
from .columns import StringEnum

if TYPE_CHECKING:
    from datetime import datetime
    from .player import Player


class PlayerUnlock(
    Base,
    TimestampMixin,
):
    """
    One feature a player has earned, as a row that outlives the curve
    that granted it.

    One row per player per unlock, written the first time the player is
    seen at or above the level the unlock sits at. Nothing deletes one.

    Why the rows are the answer
    ---------------------------
    A player's unlocks are these rows, never a recomputation of
    `leveling.yml` against their current level. The levels in that file
    are placeholders and will be retuned, and raising one above a
    player who already passed it would otherwise take a feature back
    off them. Reading the rows means the curve decides who gains an
    unlock and never who keeps one.

    `created_at` is when it was earned — `TimestampMixin` sets it on
    insert and nothing here ever updates the row, so the two can't
    disagree. `unlocked_at` reads it under the name the game uses.

    Attributes
    ----------
    player_id : `PlayerID`
        The ID of the player who earned this. Composite primary key.
    player : `Player`
        The player who earned this.
    unlock : `Unlock`
        The feature earned. Composite primary key.
    unlocked_at : `datetime`
        When it was earned.
    """

    __tablename__ = "player_unlocks"

    # ── Ownership ─────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    player: Mapped[Player] = relationship(
        "Player",
        back_populates="unlocks",
    )

    # ── Unlock ────────────────────────────────────────────────────────────────

    unlock: Mapped[Unlock] = mapped_column(
        StringEnum(Unlock),
        primary_key=True,
    )

    # ── Aliases ───────────────────────────────────────────────────────────────

    @property
    def unlocked_at(self) -> datetime:
        """Alias for created_at — when this unlock was earned."""
        return self.created_at
