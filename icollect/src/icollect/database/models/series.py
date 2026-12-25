from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    Float,
    String,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from lib.enums import (
    SeriesCategory,
    SeriesEra,
)

from .declarative import Base
from .mixins import (
    SoftDeleteMixin,
    TimestampMixin,
)
from .columns import (
    IntegerEnum,
    StringEnum
)

if TYPE_CHECKING:
    from .expansion import ExpansionRow


class SeriesRow(
    Base,
    TimestampMixin,
    SoftDeleteMixin,
):
    """
    A Pokémon TCG series — the top-level grouping of card content.

    A series owns one or more expansions. Examples include Original,
    Neo, EX, Diamond & Pearl, and Scarlet & Violet. The category
    (TCG, Pocket, etc.) is derived from the series ID prefix.

    Attributes
    ----------
    id : `str`
        Unique identifier — format: {category}-{slug}. e.g. ``"tcg-base"``.
    name : `str`
        Human-readable series name. e.g. ``"Diamond & Pearl"``.
    category : `Category`
        The category this series belongs to.
    era : `Era`
        The era this series belongs to.
    weight : `float`
        Draw pool weight. Controls how frequently cards from this series
        appear in draws relative to other series.
    release_date : `date`
        The date this series was first released.
    image_url : `str` | `None`
        URL to the series logo or artwork, or None if not set.
    expansions : `list[ExpansionRow]`
        All expansions belonging to this series.
    """

    __tablename__ = "series"

    # ── Identity ──────────────────────────────────────────────────────────────

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String,
        nullable=False,
        unique=True
    )

    # ── Metadata ──────────────────────────────────────────────────────────────

    category: Mapped[SeriesCategory] = mapped_column(
        StringEnum(SeriesCategory),
        nullable=False
    )

    era: Mapped[SeriesEra] = mapped_column(
        IntegerEnum(SeriesEra),
        nullable=False
    )

    weight: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0
    )

    release_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    image_url: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )

    # ── Relationships ─────────────────────────────────────────────────────────

    # viewonly: expansions are protected by their own series_id RESTRICT —
    # cascading here would bypass ExpansionRepository's own delete path.
    expansions: Mapped[list[ExpansionRow]] = relationship(
        "ExpansionRow",
        viewonly=True,
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        CheckConstraint(
            "weight >= 0",
            name="ck_series_weight_non_negative"
        ),
    )
    
