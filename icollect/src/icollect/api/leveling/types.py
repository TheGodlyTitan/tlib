from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import (
    dataclass,
    field,
)

if TYPE_CHECKING:
    from lib.enums import Unlock


__all__ = (
    "PlayerProgression",
    "NextUnlock",
    "XPGrant",
)


@dataclass(frozen=True, slots=True)
class NextUnlock:
    """The nearest feature a player has not earned yet, and its level."""

    unlock: Unlock
    level:  int


@dataclass(frozen=True, slots=True)
class PlayerProgression:
    """
    One player's standing on the level curve, as `/level` shows it.

    Built only for the player reading it: XP is private, and no page
    that can be opened against another player is handed one.

    Attributes
    ----------
    level : `int`
        The level their XP resolves to.
    xp : `int`
        Total XP earned across all time.
    progress : `float`
        How far through the current level they are, from 0.0 to 1.0.
        1.0 at the maximum level, where there is nothing left to fill.
    next_unlock : `NextUnlock` | `None`
        The nearest feature they have not earned, or `None` when every
        unlock they are missing is unreachable.
    """

    level:       int
    xp:          int
    progress:    float
    is_max:      bool
    unlocked:    frozenset[Unlock] = frozenset()
    next_unlock: NextUnlock | None = None


@dataclass(frozen=True, slots=True)
class XPGrant:
    """
    What one XP grant did.

    Attributes
    ----------
    total_xp : `int`
        Total XP after the grant.
    level : `int`
        The level after the grant.
    levelled_up : `bool`
        Whether the grant crossed at least one level threshold.
    unlocked : `list[Unlock]`
        Features earned by this grant, in curve order. Empty unless
        `levelled_up`.
    """

    total_xp:    int
    level:       int
    levelled_up: bool              = False
    unlocked:    list[Unlock]      = field(default_factory=list)
