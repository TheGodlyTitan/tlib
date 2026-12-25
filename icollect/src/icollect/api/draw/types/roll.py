from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from lib.enums import PrintTier
    from api.content import (
        Print,
        Card,
        Set,
    )


__all__ = (
    "RollOutcome",
)


@dataclass(frozen=True, slots=True)
class RollOutcome:
    """
    What one roll against a pool produced, before anything was written.

    Attributes
    ----------
    print : `Print`
        The print that was rolled.
    odds : `float`
        Its odds in the pool it came from, at roll time. Not recoverable
        later — see `DrawHistory`.
    pool_id : `str`
        The pool it came from. The pity pool when `was_pity` is set.
    tier : `PrintTier`
        How hard that print was to hit, scored against an even share of
        the pool it came from rather than against its odds alone — see
        `PrintTier`. `TIER_0` where there were no odds to score.
    was_pity : `bool`
        Whether the player's pity streak selected that pool.
    attempts : `int`
        Rolls taken before one cleared the recency windows. 1 means the
        first roll was accepted.
    exhausted : `bool`
        Whether the retry budget ran out and a recent repeat was accepted
        anyway. Never fails the draw.
    """

    print:   Print
    odds:    float
    pool_id: str
    tier:    PrintTier

    was_pity:  bool = False
    attempts:  int  = 1
    exhausted: bool = False

    # ── Graph ─────────────────────────────────────────────────────────────────

    @property
    def card(self) -> Card:
        """The card the rolled print belongs to."""
        return self.print.card

    @property
    def set(self) -> Set:
        """The set the rolled card belongs to."""
        return self.print.card.set
