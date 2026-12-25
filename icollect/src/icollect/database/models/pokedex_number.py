from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    ForeignKey, 
    Integer
)
from sqlalchemy.orm import ( 
    mapped_column,
    Mapped,
)

from .declarative import Base


class PokedexNumber(Base):
    """
    Maps a card to its Pokédex number(s).
    A card can have multiple Pokédex entries (e.g. TAG TEAM cards).
    """

    __tablename__ = "card_pokedex"

    # ── Identity ──────────────────────────────────────────────────────────────
    
    card_id: Mapped[str] = mapped_column(
        ForeignKey("cards.id"),
        primary_key=True,
    )
    
    # ── Metadata ──────────────────────────────────────────────────────────────
    
    number: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )
    
    # ── Constraints ───────────────────────────────────────────────────────────
    
    __table_args__ = (
        CheckConstraint(
            "number >= 1", 
            name="ck_pokedex_number_minimum"
        ),
    )