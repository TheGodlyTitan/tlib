from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    ForeignKey, 
    String,
    Float, 
)
from sqlalchemy.orm import (
    mapped_column, 
    Mapped
)

from lib.enums import CardRarity

from .declarative import Base
from .columns import StringEnum


class SetRarity(Base):
    """
    Defines the draw chance for a specific rarity within a card set.

    One row per rarity per set. Controls how frequently cards of a given
    rarity are drawn from this set relative to other rarities in the same
    set. Written once at sync time from YAML and never updated at runtime.

    `chance` values across all rarities within the same set are expected
    to sum to 100 — this is a closed list validated at the YAML/sync layer,
    not enforced by a DB-level constraint.

    Attributes
    ----------
    rarity : `CardRarity`
        The rarity this chance applies to.
    set_id : `SetID`
            The ID of the set this rarity chance belongs to.
    chance : `float`
        Draw chance for this rarity within the set. Higher values increase
        the relative frequency of draws at this rarity.
    """

    __tablename__ = "set_rarities"

    # ── Identity ──────────────────────────────────────────────────────────────
    
    rarity: Mapped[CardRarity] = mapped_column(
        StringEnum(CardRarity),
        primary_key=True,
    )
    
    set_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sets.id"),
        primary_key=True,
    )

    # ── Rate ──────────────────────────────────────────────────────────────────
    
    chance: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    
    # ── Constraints ───────────────────────────────────────────────────────────
    
    __table_args__ = (
        CheckConstraint(
            "chance >= 0 AND chance <= 100",
            name="ck_set_rarity_chance_range"
        ),
    )