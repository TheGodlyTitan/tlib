from __future__ import annotations
from typing import TYPE_CHECKING
from collections import Counter
from time import perf_counter
import logging

from pools import UnknownPoolError

from .results import SimulationResult

if TYPE_CHECKING:
    from lib.enums import CardRarity
    from api.content import Catalog
    from pools import PoolManager


__all__ = (
    "DrawSimulator",
)


LOG = logging.getLogger(__name__)

MAX_ROLLS = 100_000


class DrawSimulator:
    """
    Rolls a real pool many times and reports what came out.

    Reads the live pool manager and the live catalog and writes nothing:
    no copies issued, no history logged, no pity touched, no cooldown
    spent. It opens no session, so it is not a `get_service` service.
    """

    def __init__(
        self,
        catalog: Catalog,
        pools:   PoolManager,
    ) -> None:
        self._catalog = catalog
        self._pools   = pools

    def simulate(
        self,
        pool_id: str,
        /, *,
        rolls:   int,
    ) -> SimulationResult:
        """
        Roll a pool and tally the results by rarity and by card.

        Parameters
        ----------
        rolls : `int`
            How many rolls to make, clamped to 1-`MAX_ROLLS`.

        Raises
        ------
        `UnknownPoolError`
            If no pool has that id.
        """
        if pool_id not in self._pools:
            raise UnknownPoolError(pool_id, self._pools.pool_ids)

        pool  = self._pools.get_pool(pool_id)
        rolls = max(1, min(rolls, MAX_ROLLS))

        start     = perf_counter()
        rarities: Counter[CardRarity] = Counter()
        names:    Counter[str]        = Counter()
        prints:   set[str]            = set()

        for _ in range(rolls):
            print_id, _odds = pool.roll()
            prints.add(print_id)

            card = self._resolve(print_id)
            if card is None:
                continue

            rarities[card.rarity] += 1
            names[card.name]      += 1

        elapsed = (perf_counter() - start) * 1000
        LOG.info(
            "Simulated %d roll(s) against pool %r in %.0fms.",
            rolls,
            pool_id,
            elapsed,
        )

        return SimulationResult(
            pool_id       = pool_id,
            rolls         = rolls,
            rarities      = dict(rarities.most_common()),
            top_cards     = names.most_common(5),
            unique_prints = len(prints),
            pool_prints   = pool.print_count,
            elapsed_ms    = elapsed,
        )

    def _resolve(self, print_id: str):
        """
        Resolve a rolled print to its card.

        Returns `None` and logs a warning when the catalog does not hold
        the print, so the run tallies fewer cards than rolls rather than
        raising.
        """
        print_ = self._catalog.print(print_id)
        if print_ is None:
            LOG.warning(
                "Rolled print %r, which the catalog does not hold; pools "
                "are out of step.",
                print_id,
            )
            return None
        return print_.card
