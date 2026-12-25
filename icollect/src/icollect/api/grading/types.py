from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from datetime import datetime
    from database.models import GradingSubmission, CardCopy
    from lib.enums import CopyGrade, Currency
    from api.content import Print, Card


__all__ = (
    "PendingSubmission",
    "GradingBoard",
    "GradingClaim",
    "GradingSlot",
    "ClaimResult",
)


# ── One Slot ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class GradingSlot:
    """
    One submission the player has at the grader, ready to render.

    Every time-dependent answer derives from `read_at` rather than the
    current clock, so an embed and the components built from one slot
    cannot disagree about whether it is ready. The row keeps answering
    after the service's transaction closes, since the session is built
    with `expire_on_commit=False`.

    Attributes
    ----------
    submission : `GradingSubmission`
        The row — its cost, its currency, its timestamps and the grade
        it rolled.
    copy : `CardCopy`
        The copy that was submitted.
    print : `Print`
        The print that copy is of, resolved against the catalog.
    read_at : `datetime`
        When the board this slot belongs to was read. Timezone-aware.
    """

    submission: GradingSubmission
    copy:       CardCopy
    print:      Print
    read_at:    datetime

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def is_finished(self) -> bool:
        """Whether the wait was over when the board was read."""
        return self.read_at >= self.submission.finishes_at

    @property
    def card(self) -> Card:
        """The card the print belongs to."""
        return self.print.card

    @property
    def tag(self) -> str:
        """The copy's player-scoped tag."""
        return self.copy.tag

    @property
    def grade(self) -> CopyGrade | None:
        """
        The rolled grade, once the wait is over.

        `None` while the submission is still running, even though the
        row has carried the grade since it was submitted.
        """
        return self.submission.grade if self.is_finished else None

    @property
    def finishes_at(self) -> datetime:
        """When the submission becomes claimable. Timezone-aware."""
        return self.submission.finishes_at

    @property
    def remaining(self) -> float:
        """
        Seconds left on the wait when the board was read.

        Zero once finished, never negative.
        """
        if self.is_finished:
            return 0.0

        return (self.submission.finishes_at - self.read_at).total_seconds()

    @property
    def elapsed(self) -> float:
        """
        How far through the wait the submission was, from 0.0 to 1.0.

        Derived from the same captured instant `is_finished` reads, so
        a full bar and a finished slot always agree.
        """
        if self.is_finished:
            return 1.0

        row   = self.submission
        total = (row.finishes_at - row.submitted_at).total_seconds()

        if total <= 0:
            return 1.0

        return min(max(1.0 - self.remaining / total, 0.0), 1.0)


# ── The Board ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class GradingBoard:
    """
    Everything one player has at the grader, and how much room is left.

    `slots` can be shorter than `live`: a submission naming a print the
    catalog cannot resolve is dropped from `slots` but still occupies
    capacity, so free room is counted off `live`.

    Attributes
    ----------
    capacity : `int`
        How many submissions the player may have at once.
    live : `int`
        How many they actually have, renderable or not.
    slots : `tuple[GradingSlot, ...]`
        The live submissions that can be drawn, oldest first.
    """

    capacity: int
    live:     int
    slots:    tuple[GradingSlot, ...] = field(default_factory=tuple)

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def free(self) -> int:
        """
        How many more submissions the player may make.

        Never negative, even where the configured capacity is below
        what the player already holds.
        """
        return max(self.capacity - self.live, 0)

    @property
    def is_full(self) -> bool:
        """Whether every slot is occupied."""
        return self.live >= self.capacity

    @property
    def is_empty(self) -> bool:
        """Whether the player has nothing at the grader."""
        return self.live == 0

    @property
    def finished(self) -> tuple[GradingSlot, ...]:
        """The slots whose wait was over when the board was read."""
        return tuple(slot for slot in self.slots if slot.is_finished)


# ── The Quote ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class PendingSubmission:
    """
    What a submission would cost, before any currency has moved.

    Holds no promise: the copy can be committed elsewhere, the balance
    spent and the last slot filled while this sits on screen, so
    `submit` re-runs every check that produced it. The cost and the
    duration come from config and cannot go stale.

    Attributes
    ----------
    copy : `CardCopy`
        The copy the tag resolved to.
    print : `Print`
        The print it is of, resolved against the catalog.
    currency : `Currency`
        What the submission would be paid in.
    cost : `int`
        What it would cost, as a positive magnitude.
    duration : `int`
        How long it would take, in seconds.
    """

    copy:     CardCopy
    print:    Print
    currency: Currency
    cost:     int
    duration: int

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def card(self) -> Card:
        """The card the print belongs to."""
        return self.print.card

    @property
    def tag(self) -> str:
        """The copy's player-scoped tag."""
        return self.copy.tag


# ── One History Row ───────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class GradingClaim:
    """
    One submission a player has claimed, ready to render as a log row.

    Carries no copy: the print is resolved from the submission's own
    `print_id`, so a claim stays legible after its copy has been
    soft-deleted out of every `CopyRepository` read.

    Attributes
    ----------
    submission : `GradingSubmission`
        The claimed row, holding the grade, the cost and the dates.
    print : `Print`
        The print that was graded, resolved against the catalog.
    """

    submission: GradingSubmission
    print:      Print

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def card(self) -> Card:
        """The card the print belongs to."""
        return self.print.card

    @property
    def grade(self) -> CopyGrade | None:
        """
        The grade the copy came back with.

        `None` only on a row written before the roll, which no path
        produces.
        """
        return self.submission.grade

    @property
    def resolved_at(self) -> datetime:
        """
        When the claim was made. Timezone-aware.

        Never `None`; falls back to the submission time, which a
        claimed row never needs.
        """
        row = self.submission
        return row.resolved_at or row.submitted_at


# ── The Claim ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class ClaimResult:
    """
    What a claim wrote, as the follow-up message reports it.

    Carries the grade separately from `copy`, so reading it does not
    depend on the write having been flushed.

    Attributes
    ----------
    copy : `CardCopy`
        The copy, now graded.
    print : `Print`
        The print it is of, resolved against the catalog.
    grade : `CopyGrade`
        The grade applied.
    """

    copy:  CardCopy
    print: Print
    grade: CopyGrade

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def card(self) -> Card:
        """The card the print belongs to."""
        return self.print.card

    @property
    def tag(self) -> str:
        """The copy's player-scoped tag."""
        return self.copy.tag
