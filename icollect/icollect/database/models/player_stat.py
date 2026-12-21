from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Integer,
)
from sqlalchemy.orm import (
    mapped_column,
    relationship,
    Mapped,
)

from lib.enums import AchievementStat

from .declarative import Base
from .mixins import TimestampMixin
from .columns import StringEnum

if TYPE_CHECKING:
    from .player import Player


class PlayerStat(
    Base,
    TimestampMixin,
):
    """
    One counter a player's achievements are judged on.

    One row per player per `AchievementStat`, created the first time
    the action it counts happens. The service that owns that action
    bumps the counter inside the action's own transaction, so a counter
    is never behind the thing it counts.

    Why a counter rather than a count of the log
    --------------------------------------------
    A draw is logged through `DrawBuffer` and written by a later flush,
    so a `COUNT(*)` over `draw_history` is short by however many draws
    sit unflushed, and `DrawService` already carries compensating code
    for exactly that. A counter written in the draw's transaction has
    nothing to compensate for, and costs one upsert instead of a scan
    of a log that grows with every draw.

    The cost is a second statement of something history also records.
    They can drift, and history stays the record: a drifted counter is
    repairable from the log with one pass per stat.

    Why a missing row is zero
    -------------------------
    A player who has never drawn a rare has no `DRAWS_RARE` row, and a
    read of it is 0 rather than an error. Pre-creating a row per stat
    per player would write rows that stay at zero for most accounts'
    whole lives, and `AchievementStat` grows with every feature.

    Attributes
    ----------
    player_id : `int`
        The ID of the player this counter belongs to. Composite
        primary key.
    player : `Player`
        The player this counter belongs to.
    stat : `AchievementStat`
        Which counter this row holds. Composite primary key.
    value : `int`
        How many times the counted action has happened.
    """

    __tablename__ = "player_stats"

    # ── Ownership ─────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    player: Mapped[Player] = relationship(
        "Player",
        back_populates="stats",
    )

    # ── Counter ───────────────────────────────────────────────────────────────

    stat: Mapped[AchievementStat] = mapped_column(
        StringEnum(AchievementStat),
        primary_key=True,
    )

    value: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
