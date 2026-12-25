from __future__ import annotations
from datetime import datetime
import uuid

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Integer,
    String,
    Index,
    Uuid,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from lib.enums import (
    GradingStatus,
    CopyGrade,
    Currency,
)

from .declarative import Base
from .mixins import TimestampMixin
from .columns import (
    UTCDateTime,
    StringEnum,
    FloatEnum,
)


__all__ = (
    "GradingSubmission",
)


class GradingSubmission(
    Base,
    TimestampMixin,
):
    """
    One copy sent away to be graded, and what became of it.

    Written when a player pays to submit a copy, and updated exactly
    once more when they claim it or cancel it. The row is both the live
    slot while `status` is `SUBMITTED` and the record of the submission
    afterwards, which is what lets one index serve the slots a player
    is occupying and the history of what they have had graded.

    The grade is rolled at submit
    -----------------------------
    `grade` is set when the row is written, not when it is claimed. The
    board shows the outcome for a finished slot before the player
    claims it, so a render that had to roll would either write on a
    read or show a different tier every time it was drawn. Rolling once
    here makes the board a pure read and the claim a pure application
    of what is already on the row.

    A cancelled row keeps its grade and never applies it. Nothing reads
    the grade off a row that is not `SUBMITTED` or `CLAIMED`, so the
    player never learns the number they gave up.

    Not a `HistoryLog`
    ------------------
    `HistoryLog`'s contract is a row that is never updated and holds no
    foreign keys, and this is updated once and keeps both of its keys.
    A `SUBMITTED` row naming a copy that does not exist is not a state
    the schema should permit, and both cascades are what the feature
    wants: a purged player's submissions go with them, and a
    hard-deleted copy's go with it. So it carries `TimestampMixin`
    instead.

    Both keys are plain columns with no relationship declared on them.
    Nothing reads a submission's copy through it: the service resolves
    the copy through `CopyRepository`, because it has to write
    `CopyState` on it anyway, and the print through the catalog cache.

    `print_id` is denormalised
    --------------------------
    A submission names what was submitted, and a soft-deleted copy
    stops answering reads — `_scope()` excludes it from every inherited
    read on `CopyRepository`. Holding the print here is what lets a
    resolved submission be rendered through the catalog cache without a
    second read that deliberately includes soft-deleted copies.

    It can only disagree with `copies.print_id` if something rewrites a
    copy's print, and nothing does: provenance is immutable after
    creation. The invariant is now stated in two places, which is the
    cost.

    Attributes
    ----------
    id : `int`
        Autoincrementing primary key. Insertion order is recoverable
        from it, which is the order a player's slots read in.
    player_id : `int`
        Whose submission it is. Hard-deleted with the player.
    copy_id : `uuid.UUID`
        The copy that was submitted. Hard-deleted with the copy.
    print_id : `str`
        The print that copy is of, denormalised — see above.
    status : `GradingStatus`
        Where the submission has got to.
    grade : `CopyGrade` | `None`
        The rolled outcome, set at submit and applied at claim. None
        only on a row written before the roll, which no path produces.
    currency : `Currency`
        What the submission was paid in.
    cost : `int`
        What it cost, as a positive magnitude.
    submitted_at : `datetime`
        When it was sent. Timezone-aware.
    finishes_at : `datetime`
        When it becomes claimable: `submitted_at` plus the duration the
        card's rarity sets. Completion is this comparison and not an
        event, so nothing has to run on a clock to make a slot ready.
    resolved_at : `datetime` | `None`
        When it was claimed or cancelled, or None while it is live.
    notified_at : `datetime` | `None`
        When the player was told the wait was over, or None while they
        have not been. Stamped on the one attempt a finished
        submission gets, whether or not the message reached them.
    """

    __tablename__ = "grading_submissions"

    # ── Identity ──────────────────────────────────────────────────────────────

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    # ── Ownership ─────────────────────────────────────────────────────────────

    # CASCADE: a submission is the player's own, so a purge takes it.
    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Subject ───────────────────────────────────────────────────────────────

    # CASCADE: a submission against a copy that no longer exists is not
    # a state worth keeping.
    copy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("copies.id", ondelete="CASCADE"),
        nullable=False,
    )

    print_id: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    # ── Outcome ───────────────────────────────────────────────────────────────

    status: Mapped[GradingStatus] = mapped_column(
        StringEnum(GradingStatus),
        nullable=False,
        default=GradingStatus.SUBMITTED,
    )

    grade: Mapped[CopyGrade | None] = mapped_column(
        FloatEnum(CopyGrade),
        nullable=True,
    )

    # ── Payment ───────────────────────────────────────────────────────────────

    currency: Mapped[Currency] = mapped_column(
        StringEnum(Currency),
        nullable=False,
    )

    cost: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # ── Timestamps ────────────────────────────────────────────────────────────

    submitted_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
    )

    finishes_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime,
        nullable=True,
        default=None,
    )

    notified_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime,
        nullable=True,
        default=None,
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        # Serves both reads the feature has: the slots a player is
        # occupying (`status == SUBMITTED`) and, from version 1.2.0,
        # what they have had graded (`status == CLAIMED`). Neither read
        # spans players, so `player_id` leads.
        Index(
            "ix_grading_player_status",
            "player_id",
            "status",
        ),
        # Serves the sweep that tells players a wait is over, which is
        # the one read in the feature that spans players: the live
        # rows whose `finishes_at` has passed and whose `notified_at`
        # is still NULL.
        Index(
            "ix_grading_status_notified",
            "status",
            "notified_at",
        ),
    )

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_live(self) -> bool:
        """Return True if this submission still occupies a slot."""
        return self.status.is_live
