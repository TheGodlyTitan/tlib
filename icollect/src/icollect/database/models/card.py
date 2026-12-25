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
    mapped_column,
    relationship,
    Mapped,
)

from lib.enums import (
    CardEnergy,
    CardRarity,
    CardSubtypes,
    CardSupertype,
)

from .declarative import Base
from .mixins import (
    SoftDeleteMixin,
    TimestampMixin,
)
from .columns import (
    StringEnum,
    FlagEnum,
)

if TYPE_CHECKING:
    from database.models import (
        PokedexNumber,
        PrintRow,
        SetRow,
    )


class CardRow(
    Base,
    TimestampMixin,
    SoftDeleteMixin,
):
    """
    Core identity and metadata for a single Pokémon TCG card.

    Represents a unique card within a set — shared across all prints of
    that card. One row exists per unique card. Print-specific data such
    as variant, flags, and artwork lives on `PrintRow`.

    Written once at sync time from YAML and never updated at runtime.

    Attributes
    ----------
    id : `CardID`
        Unique identifier — format: {expansion_id}-{number}.
        e.g. ``"base1-4"``.
    name : `str`
        The card's display name. e.g. ``"Charizard"``.
    artist : `str` | `None`
        The illustrator of the card, or None if not known.
    image_url : `str` | `None`
        URL to the card image, or None if not set.
    number : `str`
        The collector number within the set. e.g. ``"4"``, ``"4/102"``.
    rarity : `Rarity`
        The rarity of this card.
    is_secret : `bool`
        Whether this is a secret rare card — numbered beyond the
        official set total.
    supertype : `Supertype`
        The card's supertype — Pokémon, Trainer, or Energy.
    subtypes : `CardSubtypes`
        Bitmask of subtypes — e.g. Basic, Stage 1, GX, Item, Supporter.
    energy : `EnergyType`
        Bitmask of energy types this card is associated with.
    weight : `float`
        Draw pool weight. Controls how frequently this card appears
        in draws relative to other cards of the same rarity.
    set_id : `SetID`
        The ID of the set this card belongs to.
    set : `SetRow`
        The parent set this card belongs to.
    prints : `list[PrintRow]`
        All prints of this card — normal, holofoil, first edition, etc.
    pokedex : `list[PokedexNumber]`
        Pokédex numbers associated with this card. Multiple entries
        exist for TAG TEAM and multi-Pokémon cards.
    """

    __tablename__ = "cards"

    # ── Identity ──────────────────────────────────────────────────────────────

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True,
    )

    # ── Metadata ──────────────────────────────────────────────────────────────

    name: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    artist: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    image_url: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    number: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    rarity: Mapped[CardRarity] = mapped_column(
        StringEnum(CardRarity),
        nullable=False,
    )

    is_secret: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    supertype: Mapped[CardSupertype] = mapped_column(
        StringEnum(CardSupertype),
        nullable=False,
    )

    subtypes: Mapped[CardSubtypes] = mapped_column(
        FlagEnum(CardSubtypes),
        nullable=False,
        default=CardSubtypes.NONE,
    )

    energy: Mapped[CardEnergy] = mapped_column(
        FlagEnum(CardEnergy),
        nullable=True,
        default=CardEnergy.NONE,
    )

    weight: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    # ── Parent ────────────────────────────────────────────────────────────────

    # RESTRICT: SetRow is shared catalog data — must not be
    # silently deletable while cards exist.
    set_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sets.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # viewonly: read-only, cards are only ever written through
    # CardRepository, never via the ORM.
    set: Mapped[SetRow] = relationship(
        "SetRow",
        viewonly=True,
    )

    # ── Children ──────────────────────────────────────────────────────────────

    # viewonly: read-only, matches PokedexNumber's own one-directional
    # design (no back-reference to CardRow) — pokedex numbers are only
    # ever written through CardRepository, never via ORM cascade.
    pokedex: Mapped[list[PokedexNumber]] = relationship(
        "PokedexNumber",
        viewonly=True,
    )

    prints: Mapped[list[PrintRow]] = relationship(
        "PrintRow",
        viewonly=True,
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        CheckConstraint(
            "weight >= 0",
            name="ck_card_weight_non_negative"
        ),
    )