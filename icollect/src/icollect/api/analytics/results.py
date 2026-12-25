from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from lib.enums import CardRarity


__all__ = (
    "SimulationResult",
)


@dataclass(frozen=True, slots=True)
class SimulationResult:
    """
    The outcome of rolling a pool without recording anything.

    Attributes
    ----------
    pool_id : `str`
        The pool that was rolled.
    rolls : `int`
        How many rolls were made.
    rarities : `dict[CardRarity, int]`
        Hits per rarity, descending by count.
    top_cards : `list[tuple[str, int]]`
        `(card name, hits)` for the most frequently rolled cards.
    unique_prints : `int`
        Distinct prints the run produced.
    pool_prints : `int`
        Drawable prints the pool holds, to compare against
        `unique_prints`.
    elapsed_ms : `float`
        How long the run took.
    """

    pool_id:       str
    rolls:         int
    rarities:      dict[CardRarity, int]
    top_cards:     list[tuple[str, int]]
    unique_prints: int
    pool_prints:   int
    elapsed_ms:    float

    def share(self, rarity: CardRarity, /) -> float:
        """
        Return a rarity's share of the run, as a percentage.

        Returns
        -------
        `float`
            Its percentage of the run, or 0.0 for an empty run.
        """
        if not self.rolls:
            return 0.0
        return self.rarities.get(rarity, 0) / self.rolls * 100
