from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Float,
    ForeignKey,
    String,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from lib.enums import PrintFlags

from .declarative import Base
from .mixins import (
    SoftDeleteMixin,
    TimestampMixin,
)
from .columns import FlagEnum

if TYPE_CHECKING:
    from .card import CardRow


class PrintRow(
    Base,
    TimestampMixin,
    SoftDeleteMixin,
):
    """
    A specific print variant of a card.

    One row per variant per card — e.g. Normal, Holofoil, First Edition.
    Carries print-specific metadata such as chance, flags, and an optional
    image override. The card's shared identity and metadata lives on `CardRow`.

    Written once at sync time from YAML and never updated at runtime.

    The primary print is the one whose `id` equals its `card_id` exactly
    (no suffix) — see `is_primary`. Because `id` is the primary key, at
    most one row can ever satisfy that per card, so primary-print
    uniqueness is guaranteed structurally and needs no separate constraint.

    Attributes
    ----------
    id : `str`
        Unique identifier. The primary print's ID equals its `card_id`
        exactly; every other print is `{card_id}{letter_suffix}`.
        e.g. ``"base1-4"`` (primary), ``"base1-4a"`` (first variant).
    variant : `str` | `None`
        The print variant's display name, or None for the primary print.
        e.g. ``"Holofoil"``, ``"1st Edition"``.
    image_url : `str` | `None`
        URL to a variant-specific card image. Falls back to the parent
        card's image when None.
    flags : `PrintFlags`
        Bitmask of feature eligibility and behaviour flags.
        Controls draw pool inclusion, trading, grading, and more.
    chance : `float`
        Draw chance. Controls how frequently this print is drawn
        relative to other prints of the same card.
    card_id : `CardID`
        The ID of the parent card this print belongs to.
    card : `CardRow`
        The parent card this print belongs to.
    """

    __tablename__ = "prints"

    # ── Identity ──────────────────────────────────────────────────────────────

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True,
    )

    variant: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    # ── Metadata ──────────────────────────────────────────────────────────────

    image_url: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    flags: Mapped[PrintFlags] = mapped_column(
        FlagEnum(PrintFlags),
        nullable=False,
        default=PrintFlags.NONE,
    )

    chance: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # ── Relationships ─────────────────────────────────────────────────────────

    # RESTRICT: CardRow is shared catalog data referenced by copies through
    # this print — must not be silently deletable while prints exist.
    card_id: Mapped[str] = mapped_column(
        ForeignKey("cards.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # viewonly: read-only, matches CardRow.prints (also viewonly) — prints
    # are only ever written through PrintRepository, never via the ORM.
    card: Mapped[CardRow] = relationship(
        "CardRow",
        viewonly=True,
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        CheckConstraint(
            "chance >= 0",
            name="ck_print_chance"
        ),
    )