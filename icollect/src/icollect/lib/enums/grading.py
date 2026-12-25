from __future__ import annotations
from enum import (
    StrEnum,
    auto,
)


__all__ = (
    "GradingStatus",
)


class GradingStatus(StrEnum):
    """
    Identifies where a grading submission has got to.

    Values are stored as lowercase slugs in `grading_submissions`.

    One enum for the lifecycle and the log
    --------------------------------------
    A submission's current status *is* the last event that happened to
    it: it was submitted, and then it was either claimed or cancelled.
    So the three events the feature records and the three states a row
    can hold are the same three names, and a second enum for the log
    would only be a copy able to disagree with this one.

    `SUBMITTED` is the only status a slot occupies. Both endings are
    terminal — nothing transitions out of `CLAIMED` or `CANCELLED` —
    which is what makes a claim idempotent without a lock: the second
    press finds no `SUBMITTED` row and refuses.

    Members
    -------
    SUBMITTED :
        At the grader, waiting. Holds the copy and a slot.
    CLAIMED :
        Collected, and the grade written onto the copy.
    CANCELLED :
        Withdrawn by the player. The rolled grade is never applied.
    """

    SUBMITTED = auto()
    CLAIMED   = auto()
    CANCELLED = auto()

    # ── Checks ────────────────────────────────────────────────────────────────

    @property
    def is_live(self) -> bool:
        """Return True if the submission still occupies a slot."""
        return self == self.SUBMITTED

    @property
    def is_resolved(self) -> bool:
        """Return True if the submission has already ended."""
        return self != self.SUBMITTED
