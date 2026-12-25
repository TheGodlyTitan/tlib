from __future__ import annotations
from dataclasses import dataclass


__all__ = (
    "DiscardOutcome",
)


@dataclass(frozen=True, slots=True)
class DiscardOutcome:
    """
    What throwing one copy away paid.

    Attributes
    ----------
    coins : `int`
        Coins credited. Zero where the card's rarity pays nothing,
        which is a completed discard all the same.
    balance : `int`
        The player's coin balance after the credit.
    """

    coins:   int
    balance: int
