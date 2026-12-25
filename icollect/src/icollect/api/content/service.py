"""
Service
~~~~~~~
The package's one handle. Every caller outside `api/content/` reaches
the live catalog, the lookups over it and both ways to replace it
through a `ContentService` rather than constructing a `CatalogBuilder`
or a `ContentSync` of its own.

A service lives for one transaction, the catalog for the whole
process. Read `.catalog` at the point of use, because an admin rebuild
replaces it under an open view.

A snapshot read is a plain method and a lookup that can reach the
database is awaited, so a signature says what it costs.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from database.repositories import (
    ExpansionRepository,
    SeriesRepository,
    CardRepository,
)

from .catalog import CatalogBuilder
from .sync    import ContentSync
from .errors  import (
    ExpansionNotFoundError,
    CategoryNotFoundError,
    SeriesNotFoundError,
    CardNotFoundError,
)
from .live    import (
    publish_catalog,
    live_catalog,
)

if TYPE_CHECKING:
    from typing import Any
    from lib.enums import SeriesCategory
    from lib.types import (
        ExpansionID,
        SeriesID,
        CardID,
    )
    from database.repositories import CrudRepository
    from database.types import AsyncSession
    from .catalog import (
        Expansion,
        Category,
        Catalog,
        Series,
        Card,
    )
    from .query   import CardQuery
    from .sync    import SyncReport
    from .config  import ContentConfig


__all__ = (
    "ContentService",
)


LOG = logging.getLogger(__name__)


class ContentService:
    """
    Reads the live catalog, and owns both ways to replace it.

    `build` and `publish` are separate because the catalog and the draw
    pools have to swap together: a caller builds the catalog, builds
    the pools against it, and publishes only once both stand, so a
    failed pool build leaves the previous consistent pair serving.

    Holding the `ContentConfig` is what keeps the four catalog settings
    unpacked into the builder's keywords in one place rather than at
    every caller that builds.

    Parameters
    ----------
    session : `AsyncSession` | `None`
        The transaction `build` and `sync` work through. Omitted by a
        caller that only reads or publishes, and both methods refuse to
        run without one.
    config : `ContentConfig`
        The `content` section, both halves.
    """

    def __init__(
        self,
        session: AsyncSession | None = None,
        *,
        config:  ContentConfig,
    ) -> None:
        self._session = session
        self._config  = config

    # ── The Live Catalog ──────────────────────────────────────────────────────

    @property
    def catalog(self) -> Catalog:
        """
        The catalog every read goes through.

        `None` before anything has published. Startup publishes before
        the API exists, so no reader meets that state.
        """
        return live_catalog()

    def publish(self, catalog: Catalog) -> None:
        """Make this catalog the one `catalog` returns from now on."""
        publish_catalog(catalog)

    async def build(self) -> Catalog:
        """
        Build a catalog from the rows currently in the database.

        Publishes nothing. The caller publishes once everything it
        rebuilds against the new catalog has been built too.

        Returns
        -------
        `Catalog`
            The new catalog, not yet serving.

        Raises
        ------
        `CatalogBuildError`
            If the catalog could not be built, or fails its integrity
            check while strict.
        """
        settings = self._config.catalog
        builder  = CatalogBuilder(
            self._require_session("build"),
            warn_above_mb   = settings.warn_above_mb,
            measure_size    = settings.measure_size,
            check_integrity = settings.check_integrity,
            strict          = settings.strict,
        )
        return await builder.build()

    # ── The YAML Sync ─────────────────────────────────────────────────────────

    async def sync(self) -> SyncReport:
        """
        Write the hand-authored content tree into the database.

        Leaves the catalog alone: the sync writes rows, and the catalog
        in memory is still the one built from the previous rows. Build
        and publish afterwards to serve the change, which keeps one
        action one action.

        Returns
        -------
        `SyncReport`
            Per-scope tallies, plus whether it committed. A report with
            failures is not an exception: the content tree carries
            per-entity failures that startup logs and continues past.

        Raises
        ------
        `ContentError`
            If the sync could not run at all.
        """
        settings = self._config.sync
        session  = self._require_session("sync")

        return await ContentSync(session, settings).sync()

    # ── The Find ──────────────────────────────────────────────────────────────

    def find_cards(
        self,
        query: CardQuery,
        /, *,
        page:  int = 0,
        size:  int = 25,
    ) -> tuple[tuple[Card, ...], int]:
        """
        Return one page of cards matching a query, and the total matched.

        The catalog answers the whole query and the page is a slice of
        that answer, so the total always counts the rows the page was
        cut from.

        Parameters
        ----------
        query : `CardQuery`
            The filters to apply. An empty query matches every card.
        page : `int`
            Zero-based page index. A page past the end is empty, and the
            total still describes the whole match.

        Returns
        -------
        `tuple[tuple[Card, ...], int]`
            One page of cards, and how many cards matched in total.
        """
        matched = self.catalog.find_cards(**query.as_filters())
        start   = page * size

        return matched[start:start + size], len(matched)

    # ── Lookups ───────────────────────────────────────────────────────────────

    async def require_category(
        self,
        category: SeriesCategory,
        /,
    ) -> Category:
        """
        Return a category, or raise because the catalog holds no series
        for it.

        A category is derived from the series at build time rather than
        stored, so there is no row to fall back on and `in_database` is
        always False.

        Raises
        ------
        `CategoryNotFoundError`
            If no series in the catalog carries this category.
        """
        found = self.catalog.category(category)

        if found is None:
            raise CategoryNotFoundError(category.value)

        return found

    async def require_series(self, series_id: SeriesID, /) -> Series:
        """
        Return a series, or raise because the catalog holds none.

        Raises
        ------
        `SeriesNotFoundError`
            If the ID is in neither the catalog nor the database, with
            `in_database` telling the two apart.
        """
        found = self.catalog.series_by_id(series_id)

        if found is None:
            raise SeriesNotFoundError(
                series_id,
                in_database = await self._in_database(
                    SeriesRepository, series_id,
                ),
            )

        return found

    async def require_expansion(
        self,
        expansion_id: ExpansionID,
        /,
    ) -> Expansion:
        """
        Return an expansion, or raise because the catalog holds none.

        Raises
        ------
        `ExpansionNotFoundError`
            If the ID is in neither the catalog nor the database, with
            `in_database` telling the two apart.
        """
        found = self.catalog.expansion(expansion_id)

        if found is None:
            raise ExpansionNotFoundError(
                expansion_id,
                in_database = await self._in_database(
                    ExpansionRepository, expansion_id,
                ),
            )

        return found

    async def require_card(self, card_id: CardID, /) -> Card:
        """
        Return a card, or raise because the catalog holds none.

        Raises
        ------
        `CardNotFoundError`
            If the ID is in neither the catalog nor the database, with
            `in_database` telling the two apart.
        """
        found = self.catalog.card(card_id)

        if found is None:
            raise CardNotFoundError(
                card_id,
                in_database = await self._in_database(
                    CardRepository, card_id,
                ),
            )

        return found

    async def _in_database(
        self,
        repository: type[CrudRepository[Any, Any]],
        entity_id:  str,
        /,
    ) -> bool:
        """
        Return whether a row the catalog missed is in the database.

        False on a service holding no session, and False on any failure:
        a database problem must not turn a not-found into a broken
        command, and the catalog miss is still the truth reported.
        """
        session = self._session

        if session is None:
            return False

        try:
            return await repository(session).get(entity_id) is not None
        except Exception:
            LOG.exception(
                "Existence check failed for %s %r",
                repository.__name__,
                entity_id,
            )
            return False

    def _require_session(self, action: str) -> AsyncSession:
        """Return the session, refusing a service constructed without one."""
        if self._session is None:
            raise RuntimeError(
                f"ContentService needs a session to {action}().",
            )
        return self._session
