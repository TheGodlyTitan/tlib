"""
Grading
~~~~~~~
A copy sent away to be appraised, paid for up front, and claimed back
with a grade on it.

A submitted copy sits at `CopyState.GRADING`, and this package is both
the only writer of that lock and the only thing honouring it. Whatever
next moves a copy's ownership has to read `state.is_available` first.

Reads `icollect.database` and `icollect.api.content`, moves currency through
`icollect.api.economy`, and gates on `icollect.api.accounts`. No client
import at all.
"""
from __future__ import annotations

from .errors import *
from .config import (
    GradingAPIConfig,
    DurationConfig,
    GradeWeights,
    CostConfig,
)
from .types import (
    PendingSubmission,
    GradingBoard,
    GradingClaim,
    GradingSlot,
    ClaimResult,
)
from .rolling import GradeRoller
from .service import GradingService


__version__ = "1.1.0"
__all__ = (
    "SubmissionNotFoundError",
    "CopyAlreadyGradedError",
    "CopyNotAvailableError",
    "PendingSubmission",
    "CopyNotFoundError",
    "GradingAPIConfig",
    "CannotAffordError",
    "NotFinishedError",
    "NoFreeSlotError",
    "DurationConfig",
    "GradingService",
    "GradingBoard",
    "GradingClaim",
    "GradingSlot",
    "GradeWeights",
    "GradeRoller",
    "ClaimResult",
    "GradingError",
    "CostConfig",
)
