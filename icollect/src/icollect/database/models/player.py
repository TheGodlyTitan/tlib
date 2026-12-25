from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import datetime

from sqlalchemy import BigInteger
from sqlalchemy.orm import (
    Mapped, 
    mapped_column, 
    relationship
)

from .declarative import Base
from .mixins import (
    SoftDeleteMixin,
    TimestampMixin,
)

if TYPE_CHECKING:
    from database.models import (
        PlayerAchievement,
        PlayerBalance,
        PlayerPreferences,
        PlayerLevel,
        PlayerUnlock,
        PlayerStat,
        PlayerPity,
        CardCopy,
    )
    

class Player(
    Base,
    TimestampMixin,
    SoftDeleteMixin,
):
    """
    A Discord user who participates in the card game.

    Created during onboarding via `/start`. Owns card copies, a level
    record, and currency balances. Additional features such as market
    listings, auction listings, grade slots, and trade offers will be
    linked here as they are implemented.

    Soft-deleted via `deleted_at` — records are never hard-deleted,
    preserving card ownership history and economy integrity.

    Attributes
    ----------
    id : `PlayerID`
        The player's Discord user ID. Used as the primary key.
    cards : `list[CardCopy]`
        All card copies owned by this player.
    level : `PlayerLevel`
        The player's current level and XP record.
    balances : `list[PlayerBalance]`
        The player's currency balances, one per currency.
    pity : `PlayerPity`
        The player's current pity counter for the draw system.
    unlocks : `list[PlayerUnlock]`
        The features this player has earned by levelling up.
    settings : `PlayerPreferences` | `None`
        Every preference this player has changed, in one row, or None
        if they have changed none.
    achievements : `list[PlayerAchievement]`
        The achievements this player has earned, one row each.
    stats : `list[PlayerStat]`
        The counters this player's achievements are judged on, one row
        per counter they have moved.
    """

    __tablename__ = "players"

    # ── Identity ──────────────────────────────────────────────────────────────
    
    id: Mapped[int] = mapped_column(
        BigInteger, 
        primary_key=True
    )
    
    # ── Components ────────────────────────────────────────────────────────────
    
    cards: Mapped[list[CardCopy]] = relationship(
        "CardCopy",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )
    
    level: Mapped[PlayerLevel] = relationship(
        "PlayerLevel",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )
    
    balances: Mapped[list[PlayerBalance]] = relationship(
        "PlayerBalance",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )
    
    pity: Mapped[PlayerPity] = relationship(
        "PlayerPity",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )
    
    unlocks: Mapped[list[PlayerUnlock]] = relationship(
        "PlayerUnlock",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )

    settings: Mapped[PlayerPreferences | None] = relationship(
        "PlayerPreferences",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )
    
    achievements: Mapped[list[PlayerAchievement]] = relationship(
        "PlayerAchievement",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )

    stats: Mapped[list[PlayerStat]] = relationship(
        "PlayerStat",
        back_populates = "player",
        cascade        = "all, delete-orphan",
    )

    # Market Listings
    # Auction Listings
    # Grade Slots
    # Items
    # Trade Offers
    
    # ── Aliases ───────────────────────────────────────────────────────────────
    
    @property
    def registered_at(self) -> datetime:
        """Alias for created_at — when this player registered."""
        return self.created_at

