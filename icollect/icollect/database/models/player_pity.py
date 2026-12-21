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

from .declarative import Base
from .mixins import TimestampMixin

if TYPE_CHECKING:
    from .player import Player


class PlayerPity(
    Base,
    TimestampMixin
):
    """
    Tracks a player's current pity counter for the draw system.

    One row per player. Counter increments on each pity-eligible draw
    and resets to zero when a non-pity rarity is drawn or pity triggers.
    Created alongside the player record during onboarding.

    Attributes
    ----------
    player_id : `int`
        The ID of the player this counter belongs to. Primary key.
    player : `Player`:
        The player this counter belongs to.
    count : `int`
        The current number of consecutive pity-eligible draws.
    """

    __tablename__ = "player_pity"

    # ── Ownership ─────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    player: Mapped[Player] = relationship(
        "Player",
        back_populates="pity",
    )
    
    # ── Counter ───────────────────────────────────────────────────────────────

    count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    