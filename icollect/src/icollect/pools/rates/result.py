from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from collections import Counter

if TYPE_CHECKING:
    from lib.types import SetID
    from ..types import PrintOdds
    from .rate import PrintRate, SetRate


__all__ = (
    "WalkResult",
)


@dataclass(frozen=True, slots=True)
class WalkResult:
    """
    Everything a single `RateWalker.walk` pass produces.

    One walk, both consumers. v1 gave `PoolBuilder` and `PoolReporter` a
    `RateWalker` each, so building a pool that also wanted a report walked
    the entire catalog twice and computed every rate twice. Here the walk
    returns a value, and whoever wants it — the builder, the reporter, or
    both — reads the same one.

    Attributes
    ----------
    prints : `tuple[PrintRate, ...]`
        Every eligible print's full rate breakdown.
    sets : `tuple[SetRate, ...]`
        Every set the walk descended into, whether or not any of its
        prints ended up eligible — callers that only want the productive
        ones filter against `print_counts`.
    """

    prints: tuple[PrintRate, ...] = ()
    sets:   tuple[SetRate, ...]   = ()

    # ── Counts ────────────────────────────────────────────────────────────────

    @property
    def print_count(self) -> int:
        """Number of eligible prints."""
        return len(self.prints)

    @property
    def set_count(self) -> int:
        """Number of sets the walk descended into."""
        return len(self.sets)

    @property
    def is_empty(self) -> bool:
        """Whether the walk found no eligible print at all."""
        return not self.prints

    # ── Derived ───────────────────────────────────────────────────────────────

    def odds(self) -> PrintOdds:
        """
        Every eligible print's id mapped to its global odds.

        Returns
        -------
        `PrintOdds`
            Print id to final odds, in walk order.
        """
        return {rate.print_id: rate.global_rate for rate in self.prints}

    def print_counts(self) -> Counter[SetID]:
        """
        Eligible print count per set.

        Returns
        -------
        `Counter[SetID]`
            Set id to how many of its prints are eligible. Sets with none
            are absent, which is the same answer as zero.
        """
        return Counter(rate.set_id for rate in self.prints)

    def total_odds(self) -> float:
        """
        The sum of every eligible print's global odds.

        A calibration figure: a pool that admits the whole catalog should
        total 1.0, and a shortfall that is not explained by exclusions
        means weights or rarity chances do not add up somewhere.

        Returns
        -------
        `float`
        """
        return sum(rate.global_rate for rate in self.prints)
