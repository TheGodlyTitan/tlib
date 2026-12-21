from __future__ import annotations
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    String,
)
from sqlalchemy.orm import (
    mapped_column,
    Mapped
)

from .mixins import TimestampMixin
from .declarative import Base


class BannedPlayer(
    Base,
    TimestampMixin,
):
    """
    Records that a Discord user is banned from using the bot.

    Deliberately independent of `Player` — no foreign key, no cascade
    relationship. A player's account and all their game data can be
    fully deleted and purged while their ban record persists here, so
    re-registering under the same Discord ID doesn't circumvent a ban.

    Attributes
    ----------
    player_id : int
        The banned Discord user's ID.
    reason : str
        Why the player was banned.
    banned_by : int
        The Discord user ID of the admin who issued the ban.
    """

    __tablename__ = "banned_players"

    # ── Identity ──────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
    )

    # ── Details ───────────────────────────────────────────────────────────────

    reason: Mapped[str] = mapped_column(
        String,
        nullable=False
    )
    
    banned_by: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    # ── Aliases ───────────────────────────────────────────────────────────────

    @property
    def banned_at(self) -> datetime:
        """Alias for created_at — when this account was banned."""
        return self.created_at