from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from .errors import EmptyPoolError
from .pool import PrintPool

if TYPE_CHECKING:
    from .rates import WalkResult
    from .types import PrintOdds
    from .config import PoolDefinition


__all__ = (
    "PoolBuilder",
)


LOG = logging.getLogger(__name__)


class PoolBuilder:
    """
    Turns one `WalkResult` into one `PrintPool`.

    A pure transform: it takes the walk's output and the build settings,
    and returns a pool. It holds no store and does no walking of its own.
    v1's builder owned a `RateWalker` and called it, which is what made a
    reported pool walk the catalog twice and made the builder impossible
    to exercise without a full catalog behind it.

    Takes values rather than a `PoolsConfig`
    ----------------------------------------
    Built once per manager and never re-read, and the three settings it
    uses are the three that are not `definitions`. Defaults match
    `PoolsConfig`'s own, so an unpacked call and a validated section
    agree on what "not specified" means.

    Parameters
    ----------
    prune_zeros : `bool`
        Whether a zero-odds print is dropped from the built pool rather
        than held and hidden.
    strict_validation : `bool`
        Whether a definition resolving to no drawable print raises
        rather than logging.
    warn_odds_deviation : `float` | `None`
        How far the summed odds may drift from 1.0 before a warning.
        Pass `None` to never warn.
    """

    def __init__(
        self,
        *,
        prune_zeros:         bool = True,
        strict_validation:   bool = True,
        warn_odds_deviation: float | None = 0.01,
    ) -> None:
        self._prune_zeros         = prune_zeros
        self._strict_validation   = strict_validation
        self._warn_odds_deviation = warn_odds_deviation

    # ── Public ────────────────────────────────────────────────────────────────

    def build(self, defn: PoolDefinition, result: WalkResult) -> PrintPool:
        """
        Build the pool for `defn` from an already-computed walk.

        Parameters
        ----------
        defn : `PoolDefinition`
            The pool being built — supplies its id, and named in logs.
        result : `WalkResult`
            The walk over `defn`, from `RateWalker.walk`.

        Returns
        -------
        `PrintPool`
            The assembled draw pool.

        Raises
        ------
        `EmptyPoolError`
            If the pool has no drawable print and `strict_validation` is
            on.
        """
        odds   = result.odds()
        pruned = 0

        if self._prune_zeros:
            odds, pruned = self._prune(odds)

        pool = PrintPool(id=defn.id, print_odds=odds)

        self._check(pool)
        self._audit(defn, pool)
        self._summarize(pool, pruned)

        return pool

    # ── Assembly ──────────────────────────────────────────────────────────────

    def _prune(self, odds: PrintOdds) -> tuple[PrintOdds, int]:
        """
        Drop prints that could never be rolled.

        Returns
        -------
        `tuple[PrintOdds, int]`
            The surviving odds, and how many entries were dropped.
        """
        kept = {
            print_id: value
            for print_id, value in odds.items()
            if value > 0
        }
        return kept, len(odds) - len(kept)

    # ── Validation ────────────────────────────────────────────────────────────

    def _check(self, pool: PrintPool) -> None:
        """
        Fail or warn on a pool nothing can be drawn from.

        Raises
        ------
        `EmptyPoolError`
            If `strict_validation` is on.
        """
        if not pool.is_empty:
            return

        if self._strict_validation:
            raise EmptyPoolError(pool.id)

        LOG.warning(
            "Pool %r has no drawable prints — every print was filtered out or "
            "has zero odds",
            pool.id,
        )

    def _audit(self, defn: PoolDefinition, pool: PrintPool) -> None:
        """
        Warn when a pool's odds do not account for all of the probability
        mass.

        An unfiltered pool holds the whole catalog, so its odds must total
        1.0; anything else is a mis-authored weight or a set whose rarity
        chances do not sum to 100. A *filtered* pool totals less by exactly
        what it removed, which is not a fault and not a figure this check
        can second-guess — so it is skipped. See
        `PoolsConfig.warn_odds_deviation`.
        """
        tolerance = self._warn_odds_deviation
        if tolerance is None:
            return
        if defn.include is not None or not defn.exclude.is_empty:
            return

        total = pool.total_odds
        if abs(total - 1.0) <= tolerance:
            return

        LOG.warning(
            "Pool %r filters nothing but its odds total %.6f, %.6f off 1.0 — "
            "check set rarity chances and draw weights",
            pool.id, total, abs(total - 1.0),
        )

    # ── Logging ───────────────────────────────────────────────────────────────

    def _summarize(self, pool: PrintPool, pruned: int) -> None:
        """Log one line per built pool, matching `CatalogBuilder`'s summary."""
        detail = f" ({pruned} pruned)" if pruned else ""
        LOG.debug(
            "[POOL] %r - %d print(s)%s, odds total %.6f",
            pool.id, pool.print_count, detail, pool.total_odds,
        )
