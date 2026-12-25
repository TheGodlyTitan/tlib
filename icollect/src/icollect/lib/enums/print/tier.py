from __future__ import annotations
from math import log10, ceil
from enum import IntEnum


__all__ = (
    "PrintTier",
)


class PrintTier(IntEnum):
    """
    How hard a print is to draw, in decades of bad luck.

    Scored against an even share
    ----------------------------
    Odds alone say nothing about how lucky a pull was: one in a thousand
    is unremarkable in a pool of ten thousand prints and extraordinary
    in a pool of ten. So the score is the print's odds multiplied by how
    many prints its pool can roll — 1.0 is what a print scores when the
    pool is even — and each tier is one decade below that.

    Pool-relative is what makes a tier stable. Adding content lowers
    every print's odds, and a band read off raw odds would promote the
    whole catalog for a change in the catalog rather than in the print.

    Members
    -------
    `TIER_0` - Unattainable. No odds to score, so never rolled.
    `TIER_1` - An even share, down to a tenth of one.
    `TIER_2` - Down to a hundredth of an even share.
    `TIER_3` - Down to a thousandth.
    `TIER_4` - Down to a ten-thousandth.
    `TIER_5` - Down to a hundred-thousandth.
    `TIER_6` - Down to a millionth.
    `TIER_7` - Down to a ten-millionth.
    `TIER_8` - A hundred-millionth or rarer. The floor takes the rest.
    """

    TIER_0 = 0
    TIER_1 = 1
    TIER_2 = 2
    TIER_3 = 3
    TIER_4 = 4
    TIER_5 = 5
    TIER_6 = 6
    TIER_7 = 7
    TIER_8 = 8

    # ── Scoring ───────────────────────────────────────────────────────────────

    @classmethod
    def of(cls, odds: float, pool_size: int) -> PrintTier:
        """
        Resolve the tier a print's odds in a pool earn it.

        Parameters
        ----------
        odds : `float`
            The print's odds in that pool. Zero or less resolves to
            `TIER_0`: a print the pool does not hold and a print handed
            over by an admin grant both report no odds, and neither was
            drawn against any.
        pool_size : `int`
            How many prints that pool can roll. Zero or less resolves to
            `TIER_0` for the same reason.

        Returns
        -------
        `PrintTier`
            The band. `TIER_1` for anything at or above a tenth of an
            even share, `TIER_8` for everything past the floor, and
            `TIER_0` only where there were no odds to score.
        """
        if odds <= 0 or pool_size <= 0:
            return cls.TIER_0

        decades = ceil(-log10(odds * pool_size))

        return cls(min(max(decades, cls.TIER_1), cls.TIER_8))
