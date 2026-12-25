from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    String,
)
from sqlalchemy.orm import (
    mapped_column,
    relationship,
    Mapped,
)

from .declarative import Base
from .mixins import TimestampMixin

if TYPE_CHECKING:
    from datetime import datetime
    from .player import Player


class PlayerAchievement(
    Base,
    TimestampMixin,
):
    """
    One achievement a player has earned, as a row that outlives the
    definition that granted it.

    One row per player per achievement, written the first time the
    player is seen to satisfy its trigger. Nothing deletes one.

    Why the rows are the answer
    ---------------------------
    A player's achievements are these rows, never a re-evaluation of
    `achievements.yml` against their current progress. The definitions
    in that file are content and will be retuned, and raising a target
    above a player who already passed it would otherwise take the
    achievement back off them.

    `created_at` is when it was earned. `TimestampMixin` sets it on
    insert and nothing here ever updates the row, so the two can't
    disagree. `earned_at` reads it under the name the game uses.

    Why the id is a plain string
    ----------------------------
    An achievement id is authored in the YAML, not declared in code, so
    there is no enum to decode it against and no closed set to validate
    it as. That is what lets a row outlive the definition that named
    it: a withdrawn id still reads back, rather than failing the read
    of everything else the player earned.

    Attributes
    ----------
    player_id : `int`
        The ID of the player who earned this. Composite primary key.
    player : `Player`
        The player who earned this.
    achievement_id : `str`
        The definition earned, as `achievements.yml` spells its id.
        Composite primary key.
    earned_at : `datetime`
        When it was earned.
    """

    __tablename__ = "player_achievements"

    # ── Ownership ─────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    player: Mapped[Player] = relationship(
        "Player",
        back_populates="achievements",
    )

    # ── Achievement ───────────────────────────────────────────────────────────

    achievement_id: Mapped[str] = mapped_column(
        String,
        primary_key=True,
    )

    # ── Aliases ───────────────────────────────────────────────────────────────

    @property
    def earned_at(self) -> datetime:
        """Alias for created_at: when this achievement was earned."""
        return self.created_at
