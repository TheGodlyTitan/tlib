from __future__ import annotations
from typing import TYPE_CHECKING
from types import MappingProxyType
from time import perf_counter
import logging

from .errors import UnknownPoolError
from .reports import PoolReporter
from .builder import PoolBuilder
from .rates import RateWalker

if TYPE_CHECKING:
    from api.content import Catalog
    from .pool import PrintPool
    from .reports import PoolReport
    from .types import PoolMap
    from .config import (
        PoolDefinition,
        PoolsConfig,
    )


__all__ = (
    "PoolManager",
)


LOG = logging.getLogger(__name__)


class PoolManager:
    """
    Owns every system-defined draw pool, built once at startup from
    `PoolsConfig`, and is the only way in to building or reporting on one.

    Nothing outside this class constructs or calls `RateWalker`,
    `PoolBuilder` or `PoolReporter`. `DrawService` and other consumers ask
    for a pool by id, or trigger a report by id.

    Reports are on demand only
    --------------------------
    Building a pool no longer reports on it. v2 wrote every reporting
    pool's tables during startup, into `output/pools/`, which cost a
    second pass over the catalog on every boot to produce files nobody
    read — the admin panel is the only consumer, and it asks for a report
    when an admin presses for one.
    """

    def __init__(
        self,
        pools:    dict[str, PrintPool],
        walker:   RateWalker,
        builder:  PoolBuilder,
        reporter: PoolReporter,
        config:   PoolsConfig,
    ) -> None:
        self._pools    = pools
        self._walker   = walker
        self._builder  = builder
        self._reporter = reporter
        self._config   = config

    # ── Construction ──────────────────────────────────────────────────────────

    @classmethod
    def build(cls, catalog: Catalog, config: PoolsConfig) -> PoolManager:
        """
        Build every configured pool.

        Parameters
        ----------
        catalog : `Catalog`
            The catalog to build pools from.
        config : `PoolsConfig`
            The pool configuration — definitions plus build behavior.

        Returns
        -------
        `PoolManager`
            The manager, holding every built pool.

        Raises
        ------
        `EmptyPoolError`
            If a definition resolves to no drawable print and
            `strict_validation` is on.
        """
        LOG.debug("Building pools...")
        start = perf_counter()

        manager = cls(
            pools    = {},
            walker   = RateWalker(catalog),
            builder  = PoolBuilder(
                prune_zeros         = config.prune_zeros,
                strict_validation   = config.strict_validation,
                warn_odds_deviation = config.warn_odds_deviation,
            ),
            reporter = PoolReporter(),
            config   = config,
        )

        for defn in config.definitions:
            manager._build_one(defn)

        LOG.debug(
            "Built %d pool(s) in %.2fms: %s",
            manager.pool_count,
            (perf_counter() - start) * 1000,
            ", ".join(manager.pool_ids) or "none",
        )
        return manager

    def _build_one(self, defn: PoolDefinition) -> PrintPool:
        """
        Walk one definition and register its pool.

        Parameters
        ----------
        defn : `PoolDefinition`
            The pool to build.

        Returns
        -------
        `PrintPool`
            The built pool, already registered.
        """
        result = self._walker.walk(defn)
        pool   = self._builder.build(defn, result)

        self._pools[defn.id] = pool

        return pool

    # ── Access ────────────────────────────────────────────────────────────────

    @property
    def pools(self) -> PoolMap:
        """
        Every built pool, keyed by id — a read-only view.

        For a caller that wants all of them at once (an admin listing, a
        calibration pass) rather than one by id. A `MappingProxyType`, as
        the catalog hands out its own maps: the manager owns rebuilding
        and nothing outside it should be replacing entries.
        """
        return MappingProxyType(self._pools)

    @property
    def pool_ids(self) -> tuple[str, ...]:
        """Every built pool's id, in definition order."""
        return tuple(self._pools)

    @property
    def pool_count(self) -> int:
        """How many pools are built."""
        return len(self._pools)

    def __contains__(self, pool_id: object) -> bool:
        return pool_id in self._pools

    def get_pool(self, pool_id: str, /) -> PrintPool:
        """
        Return the pool registered under `pool_id`.

        Parameters
        ----------
        pool_id : `str`
            The pool to look up.

        Returns
        -------
        `PrintPool`
            The requested pool.

        Raises
        ------
        `UnknownPoolError`
            If no pool is registered under `pool_id`. v1 let the bare
            `KeyError` out, which named neither the layer nor the ids that
            do exist.
        """
        pool = self._pools.get(pool_id)
        if pool is None:
            raise UnknownPoolError(pool_id, self._pools)
        return pool

    def definition(self, pool_id: str, /) -> PoolDefinition:
        """
        Return the definition behind a built pool.

        Parameters
        ----------
        pool_id : `str`
            The pool to look up.

        Returns
        -------
        `PoolDefinition`
            The matching definition.

        Raises
        ------
        `UnknownPoolError`
            If nothing defines that id.
        """
        defn = self._config.definition(pool_id)
        if defn is None:
            raise UnknownPoolError(pool_id, self._config.pool_ids)
        return defn

    # ── Rebuild ───────────────────────────────────────────────────────────────

    def rebuild(self, pool_id: str | None = None) -> None:
        """
        Rebuild one pool, or every pool, against the same catalog.

        v1's manager held its builder as a field and then never used it, so
        a pool could only ever be built during startup. Re-running a
        definition after its weights are re-authored is the whole reason to
        keep the builder around.

        Parameters
        ----------
        pool_id : `str` | `None`
            The pool to rebuild. None rebuilds all of them.

        Raises
        ------
        `UnknownPoolError`
            If `pool_id` doesn't match any configured pool.
        """
        definitions = (
            self._config.definitions if pool_id is None
            else (self.definition(pool_id),)
        )
        for defn in definitions:
            self._build_one(defn)

        LOG.info("Rebuilt %d pool(s)", len(definitions))

    # ── Reports ───────────────────────────────────────────────────────────────

    def generate_report(self, pool_id: str, /) -> PoolReport:
        """
        Render one pool's sets and prints tables, on demand.

        The pool's current odds come from the walk it was built with, but a
        report needs the per-set breakdown too, which the pool does not
        keep — so this re-walks. v1's version called a
        `PoolsConfig.get_definition()` that does not exist, with no
        arguments, and then passed the reporter a pool id where it expected
        a definition: two `AttributeError`s deep, the on-demand path had
        never been run.

        Parameters
        ----------
        pool_id : `str`
            The pool to report on.

        Returns
        -------
        `PoolReport`
            The rendered tables, and how many rows each holds.

        Raises
        ------
        `UnknownPoolError`
            If `pool_id` doesn't match any configured pool.
        """
        defn   = self.definition(pool_id)
        result = self._walker.walk(defn)
        return self._reporter.generate(defn, result)
