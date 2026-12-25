from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    BigInteger,
    ForeignKey,
    Integer,
)
from sqlalchemy.orm import (
    mapped_column,
    relationship,
    Mapped,
)

from .declarative import Base
from .columns import UTCDateTime
from .mixins import TimestampMixin

if TYPE_CHECKING:
    from .player import Player


class PlayerLevel(
    Base,
    TimestampMixin,
):
    """
    Tracks a player's total XP, and when it last carried them up a
    level.

    No level column, and no level property either. A level is what
    `api.leveling` says a total of XP is worth, so this row holds the
    total and nothing derived from it — the two cannot drift apart
    because there is only ever one of them.

    One-to-one with Player — created alongside the Player record during
    onboarding. Updated as the player earns XP through draws, trades,
    and other actions.

    Attributes
    ----------
    player_id : `PlayerID`
        The ID of the player this record belongs to. Primary key.
    player : `Player`
        The player this level record belongs to.
    total_xp : `int`
        The player's total accumulated XP across all time.
    last_level_up : `datetime` | `None`
        When the player last levelled up, or None if never.
    """

    __tablename__ = "player_levels"

    # ── Ownership ─────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    player: Mapped[Player] = relationship(
        "Player",
        back_populates="level",
    )

    # ── Progress ──────────────────────────────────────────────────────────────

    total_xp: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    last_level_up: Mapped[datetime | None] = mapped_column(
        UTCDateTime,
        nullable=True,
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        CheckConstraint(
            "total_xp >= 0",
            name="ck_player_levels_total_xp_non_negative",
        ),
    )
