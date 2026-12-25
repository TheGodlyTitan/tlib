from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime
    from lib.enums import (
        CopyGrade,
        CopyState,
        Currency,
    )


__all__ = (
    "GradingError",
    "NoFreeSlotError",
    "CopyNotFoundError",
    "CopyNotAvailableError",
    "CopyAlreadyGradedError",
    "CannotAffordError",
    "SubmissionNotFoundError",
    "NotFinishedError",
)


class GradingError(Exception):
    """Base exception for every grading error."""


# ── Submitting ────────────────────────────────────────────────────────────────
#
# The five `resolve` and `submit` both raise, in the order they are
# checked. `resolve` raises them so a quote is only ever shown for a
# submission that could actually happen, and `submit` raises them again
# because the quote is a screen a player can sit on while the facts
# behind it change.
#
# Each carries the figures rather than a worded message, so the refusal
# can say what was wrong rather than that something was.


class NoFreeSlotError(GradingError):
    """
    Every one of the player's grading slots is occupied.

    Attributes
    ----------
    live : `int`
        How many submissions the player already has at the grader.
    capacity : `int`
        How many they may have at once.
    """

    def __init__(self, live: int, capacity: int) -> None:
        self.live     = live
        self.capacity = capacity

        super().__init__(
            f"All {capacity} grading slots are in use ({live} live).",
        )


class CopyNotFoundError(GradingError):
    """
    No copy of the player's carries the tag they typed.

    The lookup is player-scoped, so a typo and a tag belonging to
    somebody else are the same refusal.

    Attributes
    ----------
    tag : `str`
        The tag as typed, for the refusal to quote back.
    """

    def __init__(self, tag: str) -> None:
        self.tag = tag

        super().__init__(f"No copy tagged {tag!r}.")


class CopyNotAvailableError(GradingError):
    """
    The copy is committed to something else.

    Attributes
    ----------
    tag : `str`
        The copy's tag.
    state : `CopyState`
        What it is committed to.
    """

    def __init__(self, tag: str, state: CopyState) -> None:
        self.tag   = tag
        self.state = state

        super().__init__(f"Copy {tag!r} is {state.value}.")


class CopyAlreadyGradedError(GradingError):
    """
    The copy has already been graded.

    A grade is written once and never revised.

    Attributes
    ----------
    tag : `str`
        The copy's tag.
    grade : `CopyGrade`
        The grade it already holds.
    """

    def __init__(self, tag: str, grade: CopyGrade) -> None:
        self.tag   = tag
        self.grade = grade

        super().__init__(f"Copy {tag!r} is already graded {grade.short}.")


class CannotAffordError(GradingError):
    """
    The player cannot cover the submission's cost.

    Attributes
    ----------
    currency : `Currency`
        What the submission is priced in.
    cost : `int`
        What it costs.
    held : `int`
        What the player holds of that currency.
    """

    def __init__(self, currency: Currency, cost: int, held: int) -> None:
        self.currency = currency
        self.cost     = cost
        self.held     = held

        super().__init__(
            f"Grading costs {cost} {currency.value} — holding {held}.",
        )

    @property
    def shortfall(self) -> int:
        """How much more of the currency the submission needed."""
        return self.cost - self.held


# ── Resolving ─────────────────────────────────────────────────────────────────
#
# What a cancel and a claim refuse on. Both address a submission by its
# ID, which autoincrements and arrives from a component the player
# pressed, so neither may assume the row is theirs or still live.


class SubmissionNotFoundError(GradingError):
    """
    The player holds no live submission with that ID.

    One refusal for three cases: the ID names nothing, it names
    somebody else's submission, or it names one already claimed or
    cancelled.

    Attributes
    ----------
    submission_id : `int`
        The ID that resolved to nothing.
    """

    def __init__(self, submission_id: int) -> None:
        self.submission_id = submission_id

        super().__init__(f"No live submission {submission_id}.")


class NotFinishedError(GradingError):
    """
    The submission is still at the grader.

    Attributes
    ----------
    finishes_at : `datetime`
        When it becomes claimable. Timezone-aware.
    """

    def __init__(self, finishes_at: datetime) -> None:
        self.finishes_at = finishes_at

        super().__init__(f"Not graded until {finishes_at.isoformat()}.")
