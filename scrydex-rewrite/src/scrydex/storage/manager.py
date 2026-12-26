from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import aclosing
from datetime import datetime
from itertools import batched
import logging

from scrydex.api import ApiPath, ScrydexResponse
from scrydex.lib import TCG

from .coverage import Coverage
from .prune_report import PruneReport
from .record_route import RecordRoute
from .repositories import (
    CardRepository,
    EntityRepository,
    ExpansionRepository,
    ProductRepository,
)
from .storage_stats import StorageStats
from .tables import FEATURE_COLUMNS, entity_tables

if TYPE_CHECKING:
    from typing import Any, Literal
    from collections.abc import AsyncIterator, AsyncGenerator, Sequence
    import aiosqlite
    from scrydex.api import StoredResponse
    from .storage import ScrydexStorage


__all__ = (
    "StorageManager",
)


LOG = logging.getLogger(__name__)

PRUNE_WINDOW = 500
"""Bodies checked by one statement. SQLite limits how many it can bind."""

REINDEX_BATCH = 200
"""Bodies rebuilt in one transaction."""

# A row older than the body does not count: the body is then the only copy of
# the newer record. Records are counted, so a body repeating an ID is kept.
PAGES_HELD = """
    SELECT r.request_key
      FROM scrydex_responses AS r
     WHERE r.request_key IN ({keys})
       AND json_type(r.body, '$.data') = 'array'
       AND json_array_length(r.body, '$.data') = (
           SELECT count(*)
             FROM json_each(r.body, '$.data') AS record
             JOIN {table} AS entity
               ON entity.id = CASE record.type WHEN 'object'
                              THEN json_extract(record.value, '$.id') END
            WHERE entity.fetched_at >= r.fetched_at
       )
"""

RECORDS_HELD = """
    SELECT r.request_key
      FROM scrydex_responses AS r
      JOIN {table} AS entity
        ON entity.id = json_extract(r.body, '$.data.id')
     WHERE r.request_key IN ({keys})
       AND entity.fetched_at >= r.fetched_at
"""

LANGUAGE = """upper(coalesce(
    json_extract(data, '$.language_code'),
    json_extract(data, '$.expansion.language_code')
))"""

REPOSITORIES: dict[str, type[EntityRepository[Any]]] = {
    "cards":      CardRepository,
    "expansions": ExpansionRepository,
    "products":   ProductRepository,
}


async def in_windows(
    rows: AsyncIterator[aiosqlite.Row], size: int,
) -> AsyncGenerator[list[aiosqlite.Row], None]:
    """Yield rows in lists of `size`, the last one possibly shorter."""
    window: list[aiosqlite.Row] = []
    async for row in rows:
        window.append(row)
        if len(window) == size:
            yield window
            window = []
    if window:
        yield window


class StorageManager:
    """Inspects, prunes, rebuilds and compacts the database.

    Reached as ``client.storage``. Rows are read out of stored bodies, so a
    body can go once its records are rows, and rows can be rebuilt while
    their body is held. Nothing here sends a request.
    """

    def __init__(self, storage: ScrydexStorage) -> None:
        self._storage = storage

    async def stats(self) -> StorageStats:
        """Return how large the database is, and what takes the space."""
        entities = {}
        for table in entity_tables():
            # Payloads are stored as ASCII, so characters are bytes.
            row = await self._storage.fetchone(
                f"SELECT count(*), coalesce(sum(length(data)), 0) FROM {table}",
            )
            assert row is not None
            if row[0]:
                entities[table] = (row[0], row[1])

        pages = await self._storage.scalar("PRAGMA page_count")
        return StorageStats(
            path      = str(self._storage.path),
            bytes     = pages * await self._storage.scalar("PRAGMA page_size"),
            responses = await self._storage.responses.totals(),
            entities  = entities,
        )

    async def coverage(self) -> list[Coverage]:
        """Return every collection read whole, with the rows held now."""
        rows = await self._storage.fetchall(
            "SELECT * FROM scrydex_coverage "
            "ORDER BY tcg, resource, expansion_id, language",
        )
        return [
            Coverage(
                tcg          = row["tcg"],
                resource     = row["resource"],
                expansion_id = row["expansion_id"],
                record_count = row["record_count"],
                held         = await self._count_held(row),
                synced_at    = datetime.fromisoformat(row["synced_at"]),
                features     = frozenset(
                    feature
                    for feature, column in FEATURE_COLUMNS.items()
                    if row[column]
                ),
                language     = row["language"] or None,
            )
            for row in rows
        ]

    async def prune(
        self,
        *,
        responses: bool | Literal["all"] = True,
        max_bytes: int | None = None,
        dry_run:   bool = False,
    ) -> PruneReport:
        """Delete the bodies whose records are all held as rows.

        Each record keeps its row, which may be newer than the body. Reading
        the collection again can cost a credit, and `reindex` can no longer
        rebuild from the body.

        Parameters
        ----------
        responses : `bool` | ``"all"``
            `True` prunes collection pages. ``"all"`` prunes single records
            too. `False` prunes nothing.
        max_bytes : `int` | `None`
            Stop once the bodies left fit in this many bytes. The oldest go
            first. `None` prunes everything it can.
        dry_run : `bool`
            Report what would go, and delete nothing.
        """
        if not responses:
            return PruneReport(0, 0)

        stored = self._storage.responses
        keys: list[str] = []
        freed  = 0

        # Chosen and deleted as the only writer, so a row that counts as held
        # cannot be rolled back, nor a body replaced, in between.
        async with self._storage.transaction():
            _, left = await stored.totals()
            # The listing must be closed before its table is written to.
            async with aclosing(stored.sizes()) as listing:
                async for window in in_windows(listing, PRUNE_WINDOW):
                    if max_bytes is not None and left <= max_bytes:
                        break
                    held = await self._find_held(window, responses == "all")
                    for row in window:
                        if max_bytes is not None and left <= max_bytes:
                            break
                        if row["request_key"] in held:
                            keys.append(row["request_key"])
                            freed += row["bytes"]
                            left  -= row["bytes"]
            if not dry_run:
                await stored.delete_keys(keys)

        if keys and not dry_run:
            LOG.info("pruned %d response(s), %d bytes", len(keys), freed)
        return PruneReport(len(keys), freed)

    async def reindex(self, tcg: TCG | str | None = None) -> int:
        """Write rows again from the stored bodies, for no credit.

        A newer row is never replaced, and data marked stale stays so.

        Parameters
        ----------
        tcg : `TCG` | `str` | `None`
            One game, or `None` for all.

        Returns
        -------
        `int`
            How many records were written.
        """
        game    = None if tcg is None else TCG(tcg)
        stored  = self._storage.responses
        written = 0
        for keys in batched(await stored.keys(game), REINDEX_BATCH):
            async with self._storage.transaction():
                for response in await stored.of_keys(keys):
                    written += await self._rebuild(response)
        LOG.info("reindexed %d record(s)", written)
        return written

    async def clear(self, *, tcg: TCG | str | None = None) -> int:
        """Delete everything held for one game, or for all.

        The bodies go too, so every record must be bought again.

        Returns
        -------
        `int`
            How many rows were deleted, in every table.
        """
        game = None if tcg is None else TCG(tcg)
        async with self._storage.transaction():
            deleted = await self._storage.responses.delete_game(game)
            for table in entity_tables(game):
                cursor   = await self._storage.execute(f"DELETE FROM {table}")
                deleted += cursor.rowcount
            await self._storage.execute(
                "DELETE FROM scrydex_reads WHERE tcg = coalesce(?, tcg)",
                (game,),
            )
            cursor   = await self._storage.execute(
                "DELETE FROM scrydex_coverage WHERE tcg = coalesce(?, tcg)",
                (game,),
            )
            deleted += cursor.rowcount
        LOG.info("cleared %d row(s) of %s", deleted, game or "every game")
        return deleted

    async def vacuum(self) -> int:
        """Shrink the file by its free pages, and return the bytes saved.

        This rewrites the whole file, and needs as much free disk space.
        """
        before = (await self.stats()).bytes
        await self._storage.vacuum()
        saved  = max(before - (await self.stats()).bytes, 0)
        LOG.info("vacuum reclaimed %d bytes", saved)
        return saved

    async def _count_held(self, row: aiosqlite.Row) -> int | None:
        """Return the rows held of a coverage row's collection."""
        route = RecordRoute.of(row["tcg"], row["resource"])
        if route is None:
            return None
        where, binds = ["1"], []
        if row["expansion_id"]:
            where.append("expansion_id = ?")
            binds.append(row["expansion_id"])
        if row["language"]:
            where.append(f"{LANGUAGE} = upper(?)")
            binds.append(row["language"])
        return await self._storage.scalar(
            f"SELECT count(*) FROM {route.table} WHERE {" AND ".join(where)}",
            binds,
        )

    async def _rebuild(self, stored: StoredResponse) -> int:
        """Write the records of one stored body, and return how many."""
        route = RecordRoute.of_path(ApiPath.parse(stored.path))
        if route is None:
            return 0
        response   = ScrydexResponse.from_stored(stored)
        repository = REPOSITORIES[route.kind](
            self._storage.connection, route.prefix,
        )
        # The body stays, for a release that can read what this one skips.
        written = await repository.store(response, replayed=True)
        return sum(written.values())

    async def _find_held(
        self, rows: Sequence[aiosqlite.Row], singles: bool,
    ) -> set[str]:
        """Return the keys of the bodies whose every record is a row.

        Parameters
        ----------
        singles
            Whether to consider single records as well as pages.
        """
        groups: dict[tuple[str, bool], list[str]] = {}
        for row in rows:
            path  = ApiPath.parse(row["path"])
            route = RecordRoute.of_path(path)
            if route is not None and (path.is_collection or singles):
                key = (route.table, path.is_collection)
                groups.setdefault(key, []).append(row["request_key"])

        held: set[str] = set()
        for (table, is_collection), keys in groups.items():
            query   = PAGES_HELD if is_collection else RECORDS_HELD
            matched = await self._storage.fetchall(
                query.format(table=table, keys=", ".join("?" * len(keys))),
                keys,
            )
            held.update(row["request_key"] for row in matched)
        return held
