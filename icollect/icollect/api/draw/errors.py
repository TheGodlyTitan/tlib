from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from lib.types import CopyID


__all__ = (
    "DrawError",
    "DrawPoolInconsistencyError",
    "MaxAttemptsReached",
    "CopyNotDiscardable",
    "DrawPoolUnavailable",
)


# ── Base ──────────────────────────────────────────────────────────────────────

class DrawError(Exception):
    """Base class for every draw-layer error."""


# ── Faults ────────────────────────────────────────────────────────────────────
#
# Conditions that should not happen. These are bugs surfacing, not states
# to route around, so none of them is a `CheckFailure` and none has a
# friendly embed — they reach the cog's generic handler and get logged.

class DrawPoolInconsistencyError(DrawError):
    """
    Raised when a rolled ID can't be resolved in the catalog.

    The pool and the catalog have gone out of sync. Pools are built from
    the catalog, so this is a bug rather than a state to route around.

    Attributes
    ----------
    print_id : `str`
        The rolled print ID that could not be found in the catalog.
    """

    def __init__(self, print_id: str) -> None:
        self.print_id = print_id
        super().__init__(
            f"Pool rolled print {print_id!r}, but it no longer exists "
            f"in the catalog. Pool and catalog have gone out of sync."
        )


class MaxAttemptsReached(DrawError):
    """
    Raised when a bounded retry loop exhausts its budget without a result.

    For loops with no acceptable fallback. Recency is not one of them: it
    accepts a repeat instead.

    Attributes
    ----------
    attempts : `int`
        The number of attempts made before giving up.
    detail : `str`
        Optional additional details to the failure.
    """

    def __init__(self, attempts: int, detail: str = "") -> None:
        self.attempts = attempts
        message = f"Exhausted {attempts} attempts"
        if detail:
            message += f" — {detail}"
        super().__init__(message)


class CopyNotDiscardable(DrawError):
    """
    Raised when a copy cannot be thrown away.

    The copy is already gone, or it is not the discarding player's.

    Attributes
    ----------
    copy_id : `CopyID`
        The copy that could not be discarded.
    """

    def __init__(self, copy_id: CopyID) -> None:
        self.copy_id = copy_id
        super().__init__(
            f"Copy {copy_id} has already been discarded, or is not the "
            f"player's to discard.",
        )


# ── Refusals ──────────────────────────────────────────────────────────────────
#
# A state the player can legitimately be in, with an embed that explains
# it. Not a `CheckFailure`: the roller raises this from inside a service
# call, so it reaches the cog as a `CommandInvokeError` to unwrap either
# way, and carrying a client base here would make every module that
# imports the draw service need discord.py installed.
#
# `DrawFeatureDisabled` and `ChallengeFailed` are raised and handled only
# by the cog, so they live in `icollect.bot.errors` with their base.

class DrawPoolUnavailable(DrawError):
    """
    Raised when the pool a draw would roll has nothing drawable.

    Distinct from `DrawFeatureDisabled`: the feature is on and the player
    is eligible, but there is no content to give them.

    Attributes
    ----------
    pool_id : `str`
        The pool that had nothing to roll.
    """

    def __init__(self, pool_id: str) -> None:
        self.pool_id = pool_id
        super().__init__(
            f"Draw pool {pool_id!r} has no drawable prints — nothing to draw."
        )

