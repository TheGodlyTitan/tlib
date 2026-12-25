from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import datetime
import uuid

from sqlalchemy import (
    UniqueConstraint,
    CheckConstraint,
    BigInteger,
    ForeignKey,
    Integer,
    String,
    Index,
    Uuid,
    func,
)
from sqlalchemy.orm import (
    Mapped, 
    mapped_column, 
    relationship
)

from lib.enums import (
    CopyGrade,
    CopyState,
    CopySource
)
from lib.short_code import ShortCode

from .declarative import Base
from .mixins import (
    SoftDeleteMixin,
    TimestampMixin,
)
from .columns import (
    UTCDateTime,
    FloatEnum, 
    StringEnum
)

if TYPE_CHECKING:
    from database.models import (
        PrintRow,
        CardRow,
        Player,
    )


class CardCopy(
    Base,
    TimestampMixin,
    SoftDeleteMixin,
):
    """
    A player-owned instance of a specific card print.

    Created when a player obtains a card through any means — drawing,
    trading, forging, or rewards. Tracks the card and print it represents,
    the player who owns it, grading status, provenance, and lifecycle state.

    Provenance is immutable after creation — obtain_method, print_sequence,
    originator_id, and obtained_at reflect the original acquisition and are
    never updated, even if the card is traded or transferred.

    Soft-deleted via deleted_at for normal removal. Hard delete (account
    purge) cascades from Player, see player_id below.
    
    Attributes
    ----------
    id : `uuid.UUID`
        Unique identifier for this card copy.
    tag : `CopyTag`
        Player-scoped short identifier used to reference this copy. Unique per player.
    card_id : `str`
        The ID of the card this copy represents.
    print_id : `str`
        The ID of the specific print this copy is of.
    player_id : `int`
        The ID of the current owner.
    grade : `Grade` | `None`
        The grade assigned to this copy, or None if ungraded.
    obtain_method : `ObtainMethod`
        How this copy was originally obtained.
    print_sequence : `int`
        The sequence number of this copy among all copies of the same print globally.
    originator_id : `int`
        The ID of the player who first obtained this copy.
    state : `CardState`
        The current lifecycle state of this copy.
    obtained_at : `datetime`
        When this copy was obtained by the current owning player
    """

    __tablename__ = "copies"

    # ── Identity ─────────────────────────────────────────────────────────────
    
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    
    tag: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default=ShortCode.generate,
    )

    # ── Card & Print ─────────────────────────────────────────────────────────
    
    # RESTRICT: shared content data; must not be silently deleted while
    # copies reference it.
    card_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("cards.id", ondelete="RESTRICT"),
        nullable=False,
    )
    
    print_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("prints.id", ondelete="RESTRICT"),
        nullable=False,
    )
    
    # viewonly: read-only, provenance is immutable. foreign_keys explicit
    # since CardCopy has multiple FK columns.
    card: Mapped[CardRow] = relationship(
        "CardRow",
        foreign_keys=[card_id],
        viewonly=True,
    )
    
    print: Mapped[PrintRow] = relationship(
        "PrintRow",
        foreign_keys=[print_id],
        viewonly=True
    )

    # ── Ownership ────────────────────────────────────────────────────────────

    # CASCADE: copies are exclusively owned — deleting the player should
    # take them along, unlike shared content data above.
    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )
    
    player: Mapped[Player] = relationship(
        "Player",
        back_populates="cards",
    )

    # ── Metadata ──────────────────────────────────────────────────────────────
    
    source: Mapped[CopySource] = mapped_column(
        StringEnum(CopySource),
        nullable=False,
    )
    
    originator_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
    )
    
    obtained_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
        server_default=func.now(),
    )
    
    print_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    
    # ── State ────────────────────────────────────────────────────────────────
    
    state: Mapped[CopyState] = mapped_column(
        StringEnum(CopyState),
        nullable=False,
        default=CopyState.initial(),
    )

    # ── Grading ──────────────────────────────────────────────────────────────
    
    grade: Mapped[CopyGrade | None] = mapped_column(
        FloatEnum(CopyGrade),
        nullable=True,
        index=True,
    )
    
    graded_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime,
        nullable=True,
        default=None,
    )
    
    # ── Constraints ───────────────────────────────────────────────────────────
    
    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "tag",
            name="uq_copy_player_tag",
        ),
        CheckConstraint(
            "grade >= 1.0 AND grade <= 10.0",
            name="ck_copy_grade_range",
        ),
        UniqueConstraint(
            "print_id",
            "print_sequence",
            name="uq_copy_print_sequence",
        ),
        # Added for `CopyRepository.counts_by_print`. `player_id` alone
        # is already indexed as the leading column of
        # `uq_copy_player_tag` above, so the filter was never the
        # problem; grouping by `print_id` under it was, and fell back to
        # a temporary B-tree.
        #
        # Nothing in production groups that way any more: the binder
        # reads copies rather than counts, through `get_by_player`,
        # which the leading column serves. The index is left in place
        # for the grouped count itself, which the repository still
        # offers; dropping it is a migration and nobody has measured
        # what it costs to keep.
        Index(
            "ix_copies_player_print",
            "player_id",
            "print_id",
        ),
    )

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_graded(self) -> bool:
        """Return True if this copy has been graded."""
        return self.grade is not None
    
    @property
    def is_native(self) -> bool:
        """Return True if this copy is still held by its original owner."""
        return self.player_id == self.originator_id
    
    @property
    def is_original(self) -> bool:
        """Return True if this is the original copy of this print."""
        return self.print_sequence == 1