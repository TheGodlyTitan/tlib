from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
from bisect import bisect_right
import logging
import random

from .errors import EmptyPoolError

if TYPE_CHECKING:
    from random import Random
    from lib.types import PrintID
    from .types import PrintOdds


__all__ = (
    "PrintPool",
)


LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PrintPool:
    """
    A flat draw pool — one roll against precomputed global odds per print.

    The two-stage derivation (set selection, then print selection) happens
    in `RateWalker`; this pool holds only the final, fully compounded
    result. Nothing about rolling needs to know how a print's odds were
    derived, only what they are.

    Rolling
    -------
    The roll table — the drawable print ids and their running cumulative
    weights — is built once, at construction, and the roll is a single
    `bisect` into it. v1 rebuilt two full lists from the odds mapping on
    *every* `roll()` call, which is the hottest path in the application:
    once per draw, up to `recency.max_attempts` times when the recency
    window rejects a repeat, and up to 200 times for a single
    `draw_rarity`. On a catalog-wide pool that is two lists of tens of
    thousands of entries built and thrown away per roll.

    Zero odds
    ---------
    A print with zero odds is held but not drawable, and `print_odds`
    keeps it or not according to `prune_zeros` — that switch controls
    visibility, never behavior. The roll table admits only positive
    weights, so `is_empty` means "nothing can be rolled" rather than
    "nothing is listed". v1 conflated the two: a pool whose every print
    had zero odds reported itself non-empty, passed the build-time empty
    check, satisfied `DrawService`'s fallback test, and then raised
    `ValueError: Total of weights must be greater than zero` from inside
    `random.choices` on the first draw.

    Attributes
    ----------
    id : `str`
        The pool's id, matching its `PoolDefinition`.
    print_odds : `PrintOdds`
        Every print held, mapped to its final odds.
    """

    id:         str
    print_odds: PrintOdds

    # The roll table. Derived, never passed in, hence init=False and the
    # `object.__setattr__` below, which is how a frozen dataclass populates
    # a derived field (the catalog builder wires its whole graph the same
    # way). Immutability after construction is the guarantee that matters.
    _ids:  tuple[PrintID, ...] = field(init=False, repr=False, compare=False, default=())
    _cume: tuple[float, ...]   = field(init=False, repr=False, compare=False, default=())

    def __post_init__(self) -> None:
        ids:     list[PrintID] = []
        cume:    list[float]   = []
        running: float         = 0.0

        for print_id, odds in self.print_odds.items():
            if odds <= 0:
                continue
            running += odds
            ids.append(print_id)
            cume.append(running)

        object.__setattr__(self, "_ids", tuple(ids))
        object.__setattr__(self, "_cume", tuple(cume))

    # ── Composition ───────────────────────────────────────────────────────────

    @property
    def is_empty(self) -> bool:
        """Whether this pool has nothing that can be rolled."""
        return not self._ids

    @property
    def print_count(self) -> int:
        """How many prints can actually be rolled."""
        return len(self._ids)

    @property
    def total_count(self) -> int:
        """
        How many prints are held, drawable or not.

        Equal to `print_count` unless the pool was built with
        `prune_zeros` off, in which case the difference is the zero-odds
        prints kept for inspection.
        """
        return len(self.print_odds)

    @property
    def total_odds(self) -> float:
        """
        The sum of every drawable print's odds.

        1.0 for a pool that admits the whole catalog; below that by
        whatever its filters removed.
        """
        return self._cume[-1] if self._cume else 0.0

    def odds_of(self, print_id: PrintID | str, /) -> float:
        """
        Return one print's odds in this pool.

        Parameters
        ----------
        print_id : `PrintID` | `str`
            The print to look up.

        Returns
        -------
        `float`
            Its odds, or 0.0 if this pool does not hold it — a print that
            cannot be rolled and a print that is absent have the same
            answer.
        """
        return self.print_odds.get(print_id, 0.0)

    def __contains__(self, print_id: object) -> bool:
        return print_id in self.print_odds

    # ── Rolling ───────────────────────────────────────────────────────────────

    def roll(self, rng: Random | None = None) -> tuple[PrintID, float]:
        """
        Roll once against this pool's odds.

        Parameters
        ----------
        rng : `Random` | `None`
            Source of randomness. Defaults to the `random` module's shared
            instance, which is what production wants; a caller that needs
            a reproducible sequence — a test, or a simulation — passes its
            own seeded `Random`. v1 reached for the module directly, so
            neither was possible without patching the module.

        Returns
        -------
        `tuple[PrintID, float]`
            The selected print's id and its odds at roll time.

        Raises
        ------
        `EmptyPoolError`
            If nothing in this pool can be rolled. v1 raised whatever
            `random.choices` happened to raise — `IndexError` for an empty
            pool, `ValueError` for an all-zero one — neither of which
            named the pool or was catchable as a pool error.
        """
        if self.is_empty:
            raise EmptyPoolError(self.id)

        source = rng if rng is not None else random
        target = source.random() * self._cume[-1]

        # `hi` is clamped one short of the end, as CPython's own
        # `random.choices` does: `random()` is strictly below 1.0, but the
        # multiplication above can still round up to the total, and that
        # would index past the table.
        index    = bisect_right(self._cume, target, 0, len(self._cume) - 1)
        print_id = self._ids[index]
        odds     = self.print_odds[print_id]

        LOG.debug("Rolled: pool=%s print=%s odds=%s", self.id, print_id, odds)
        return print_id, odds
