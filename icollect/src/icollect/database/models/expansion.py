from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    String,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from lib.enums import ExpansionType

from .declarative import Base
from .columns import StringEnum
from .mixins import (
    SoftDeleteMixin,
    TimestampMixin,
)

if TYPE_CHECKING:
    from database.models import (
        SeriesRow,
        SetRow,
    )


class ExpansionRow(
    Base,
    TimestampMixin,
    SoftDeleteMixin
):
    """
    A Pokémon TCG expansion grouping.

    An expansion is a named release that groups one or more sets together.
    Cards belong to sets, not directly to expansions. Examples include
    Base Set, Jungle, EX Ruby & Sapphire, and Scarlet & Violet.

    Written once at sync time from YAML and never updated at runtime.

    Attributes
    ----------
    id : `ExpansionID`
        Unique identifier for this expansion. e.g. ``"base1"``.
    name : `str`
        Human-readable expansion name. e.g. ``"Base Set"``.
    code : `str`
        Official set code assigned by the Pokémon Company.
        e.g. ``"BS"``, ``"JU"``.
    type : `ExpansionType`
        The expansion type — standard, special, promo, etc.
    series_id : `SeriesID`
        The ID of the parent series this expansion belongs to.
    series : `SeriesRow`
        The parent series this expansion belongs to.
    sets : `list[SetRow]`
        All sets belonging to this expansion. An expansion may contain
        multiple sets — e.g. a core set and a holofoil subset.
    release_date : `date`
        The date this expansion was first released.
    weight : `float`
        Draw pool weight. Controls how frequently cards from this
        expansion appear in draws relative to other expansions in
        the same series.
    symbol_url : `str` | `None`
        URL to the expansion symbol image, or None if not set.
    logo_url : `str` | `None`
        URL to the expansion logo image, or None if not set.
    """

    __tablename__ = "expansions"

    # ── Identity ──────────────────────────────────────────────────────────────

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    code: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    type: Mapped[ExpansionType] = mapped_column(
        StringEnum(ExpansionType),
        nullable=False
    )

    # ── Hierarchy ─────────────────────────────────────────────────────────────

    # RESTRICT: SeriesRow is shared catalog data — must not be
    # silently deletable while expansions exist.
    series_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("series.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # viewonly: read-only, expansions are only ever written through
    # ExpansionRepository, never via the ORM.
    series: Mapped[SeriesRow] = relationship(
        "SeriesRow",
        viewonly=True,
    )

    # ── Relationships ─────────────────────────────────────────────────────────

    # viewonly: sets have their own RESTRICT protection against cards
    # (see SetRow.set_id — wait, CardRow.set_id) — cascading their
    # deletion from here would bypass SetRepository's own protected
    # delete path. Sets are only ever written through SetRepository.
    sets: Mapped[list[SetRow]] = relationship(
        "SetRow",
        viewonly=True,
    )

    # ── Metadata ──────────────────────────────────────────────────────────────

    release_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    weight: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0
    )

    # ── Images ────────────────────────────────────────────────────────────────

    symbol_url: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )

    logo_url: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        CheckConstraint(
            "weight >= 0",
            name="ck_expansion_weight_non_negative"
        ),
    )