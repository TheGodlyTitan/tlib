from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Boolean,
    String,
    Float,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from .declarative import Base
from .mixins import (
    SoftDeleteMixin,
    TimestampMixin,
)

if TYPE_CHECKING:
    from database.models import (
        ExpansionRow,
        SetRarity,
        CardRow,
    )


class SetRow(
    Base,
    TimestampMixin,
    SoftDeleteMixin,
):
    """
    A specific Pokémon TCG set within an expansion.

    The primary unit for the draw pool — rarity weights and card
    eligibility are defined at the set level. An expansion may contain
    multiple sets, e.g. a core set and a holofoil subset.

    Written once at sync time from YAML and never updated at runtime,
    except for `rate`, which is recomputed whenever any weight in the
    series/expansion/set hierarchy changes.

    Attributes
    ----------
    id : `SetID`
        Unique identifier for this set. e.g. ``"base_set"``.
    name : `str`
        Human-readable set name. e.g. ``"Base Set"``.
    is_subset : `bool`
        Whether this is a subset of its parent expansion rather than
        the primary set. e.g. a holofoil variant set.
    expansion_id : `ExpansionID`
        The ID of the parent expansion this set belongs to.
    expansion : `ExpansionRow`
        The parent expansion this set belongs to.
    printed_total : `str`
        The official printed total of cards in this set as declared
        by the Pokémon Company. Stored as a string to accommodate
        non-numeric totals such as ``"102+"``.
    weight : `float`
        Draw pool weight. Controls how frequently cards from this set
        appear in draws relative to other sets in the same expansion.
    rarities : `list[SetRarity]`
        Rarity weight entries for this set. Defines which rarities
        are drawable and at what weight.
    cards : `list[CardRow]`
        All cards belonging to this set.
    """

    __tablename__ = "sets"

    # ── Identity ──────────────────────────────────────────────────────────────

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    is_subset: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )

    # ── Hierarchy ─────────────────────────────────────────────────────────────

    # RESTRICT: ExpansionRow is shared catalog data — must not be
    # silently deletable while sets exist.
    expansion_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("expansions.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # viewonly: read-only, sets are only ever written through
    # SetRepository, never via the ORM.
    expansion: Mapped[ExpansionRow] = relationship(
        "ExpansionRow",
        viewonly=True,
    )

    # ── Metadata ──────────────────────────────────────────────────────────────

    printed_total: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    weight: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0
    )

    # ── Relationships ─────────────────────────────────────────────────────────

    # cascade: rarities have no independent existence and nothing else
    # references them, deleting the set should delete its rarities.
    rarities: Mapped[list[SetRarity]] = relationship(
        "SetRarity",
        cascade="all, delete-orphan",
    )

    # viewonly: read-only, matches CardRow.set (also viewonly) — cards
    # are only ever written through CardRepository, never via ORM
    # cascade from SetRow.
    cards: Mapped[list[CardRow]] = relationship(
        "CardRow",
        viewonly=True,
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        CheckConstraint(
            "weight >= 0",
            name="ck_set_weight_non_negative"
        ),
    )