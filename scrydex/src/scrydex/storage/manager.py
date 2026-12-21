"""Inspecting, pruning, rebuilding and compacting the database.

Entity rows are derived from the stored response bodies, so a body whose
every record is already a row carries nothing the database does not hold
twice. That is what makes `StorageManager.prune` a size reduction rather
than a loss, and what makes `StorageManager.reindex` free. The two are
not inverses: once `prune` has taken a body there is nothing left to
replay it from, and a later sweep buys that page again.

`prune` deletes nothing it has not proved is held. The predicate is that
every record in the body is a row, counted in SQL against the table the
body's path routes to, and a body that fails it is left alone whatever
the cap says.

Nothing here imports a game namespace. The entity and product write
paths need a table prefix and no model, so a rebuild runs on
`CardRepository`, `ExpansionRepository` and `ProductRepository` with the
prefix composed the way `ScrydexStorage` composes it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
from contextlib import aclosing
from datetime import datetime
import logging

from scrydex.api import (
    ScrydexResponse,
    path_parts,
)
from scrydex.account import Feature
from scrydex.lib import TCG

from .repositories import (
    COVERAGE_FLAGS,
    CardRepository,
    ExpansionRepository,
    ProductRepository,
)

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        AsyncIterator,
        Sequence,
        Literal,
        Any,
    )
    import aiosqlite
    from .storage import ScrydexStorage


__all__ = (
    "StorageStats",
    "PruneReport",
    "Coverage",
    "StorageManager",
)


LOG = logging.getLogger(__name__)


ENTITIES = {
    "cards":      "cards",
    "expansions": "expansions",
    "products":   "products",
}
"""The resource segment of a request path, to the entity table its
records are rows in.

Cards, expansions and products: the three table shapes a repository here
can write without a model. A listings body is read by Pokemon's own
repository, which storage cannot import, so it is neither pruned nor
reindexed.
"""


PRODUCTS = frozenset({TCG.POKEMON, TCG.ONE_PIECE})
"""The games that have a products table, which is the games whose schema
file declares one (``storage/schema/pokemon.sql``,
``storage/schema/one_piece.sql``).

A products path of any other game would route to a table that does not
exist, and a body is left alone rather than asked about against one.
"""


def table_for(tcg: str, resource: str) -> str | None:
    """Return the entity table a game's records of one resource are
    rows in.

    Parameters
    ----------
    tcg : `str`
        The game segment of a request path.
    resource : `str`
        The resource segment of a request path.

    Returns
    -------
    `str` | `None`
        The table name, or `None` for a pair this module cannot account
        for: the usage endpoint, a resource with no shared entity table,
        a game that has no products table, or a game that is no longer a
        `TCG`. Such a body is left alone rather than guessed at.
    """
    entity = ENTITIES.get(resource)
    if entity is None:
        return None
    try:
        game = TCG(tcg)
    except ValueError:
        return None
    if entity == "products" and game not in PRODUCTS:
        return None
    return f"scrydex_{game.package}_{entity}"


def route_for(path: str) -> tuple[str, bool] | None:
    """Return the entity table a stored body's records are rows in, and
    whether the body is a collection.

    Parameters
    ----------
    path : `str`
        The request path the body was fetched from.

    Returns
    -------
    `tuple[str, bool]` | `None`
        The table name and whether the path names a collection. `None`
        wherever `table_for` answers `None`.
    """
    tcg, resource, _ = path_parts(path)
    table = table_for(tcg, resource)
    if table is None:
        return None
    # The segments past the version alternate resource, id, resource, so
    # a path ending on its resource is a collection and one ending on an
    # id is a single record: `.../expansions/sv1/cards` is the first and
    # `.../cards/sv1-1` the second.
    return table, path.rstrip("/").endswith(resource)


async def windows(
    rows: AsyncIterator[aiosqlite.Row], size: int,
) -> AsyncGenerator[list[aiosqlite.Row], None]:
    """Yield a stream of rows in lists of `size`.

    Lets one question be asked of a batch of rows without collecting the
    whole stream first.

    Parameters
    ----------
    rows : `AsyncIterator[aiosqlite.Row]`
        The stream to batch.
    size : `int`
        How many rows a full batch holds.

    Yields
    ------
    `list[aiosqlite.Row]`
        Each batch. The last one holds whatever is left, and no batch is
        empty.
    """
    window: list[aiosqlite.Row] = []
    async for row in rows:
        window.append(row)
        if len(window) == size:
            yield window
            window = []
    if window:
        yield window


RECORDS_HELD = """
    SELECT r.request_key
      FROM scrydex_responses AS r
     WHERE r.request_key IN ({keys})
       AND json_array_length(r.body, '$.data') = (
           SELECT count(*)
             FROM json_each(r.body, '$.data') AS record
             JOIN {table} AS entity
               ON entity.id = json_extract(record.value, '$.id')
       )
"""
"""Which of these collection bodies have every record held as a row.

Counted rather than tested with ``NOT EXISTS``, which is the stricter of
the two: a body whose ``data`` array repeats an id has more records than
rows and is left alone.
"""

REINDEX_BATCH = 200
"""How many stored responses one `reindex` transaction rebuilds.

A batch interrupted loses at most `REINDEX_BATCH - 1` rebuilt rows, and
entity rows are derived, so the next `reindex` writes them again for no
credit.

Notes
-----
Unmeasured.
"""

RECORD_HELD = """
    SELECT r.request_key
      FROM scrydex_responses AS r
     WHERE r.request_key IN ({keys})
       AND EXISTS (
           SELECT 1 FROM {table} AS entity
            WHERE entity.id = json_extract(r.body, '$.data.id')
       )
"""
"""The same question of single-record bodies, whose ``data`` is an
object."""

PRUNE_WINDOW = 500
"""How many stored responses one pass of `prune`'s predicate asks about.

A window and not the whole table, because the listing streams and
collecting every row to ask one large question would put back the
`fetchall` it removed. 500 rows of key, path and size is a few tens of
kilobytes, and inside SQLite's bind-parameter limit.

Notes
-----
Unmeasured as a size.
"""


@dataclass(frozen=True, slots=True)
class StorageStats:
    """What the database holds, and what it costs on disk.

    Attributes
    ----------
    path : `str`
        The database file, or ``":memory:"``.
    bytes : `int`
        The file's size in bytes, pages times page size, indexes
        included.
    responses : `tuple[int, int]`
        How many stored responses there are, and how many bytes of body
        they hold.
    entities : `dict[str, tuple[int, int]]`
        Per entity table, how many rows it holds and how many bytes of
        payload. A table holding no rows is left out.
    """

    path: str
    bytes: int
    responses: tuple[int, int]
    entities: dict[str, tuple[int, int]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PruneReport:
    """What a prune removed, or would have removed.

    Attributes
    ----------
    rows : `int`
        How many stored responses were deleted.
    bytes : `int`
        How many bytes of body were freed. Not file bytes, which only
        `StorageManager.vacuum` returns.
    """

    rows: int
    bytes: int


@dataclass(frozen=True, slots=True)
class Coverage:
    """What the API said one collection holds, against what is held.

    One of these per game, resource and expansion.

    Attributes
    ----------
    tcg : `str`
        The game the collection belongs to.
    resource : `str`
        The resource the collection is of.
    expansion_id : `str`
        The expansion the collection is confined to, or `""` for a
        collection spanning the game.
    record_count : `int`
        How many records the API said the collection holds.
    held : `int` | `None`
        How many rows the database holds for this scope, or `None`
        where the scope cannot be routed to a table, which is not zero.
    synced_at : `datetime`
        When the collection was last swept whole.
    features : `frozenset[Feature]`
        What the plan served the sweep, which no row count can recover.
    """

    tcg: str
    resource: str
    expansion_id: str
    record_count: int
    held: int | None
    synced_at: datetime
    features: frozenset[Feature]

    @property
    def complete(self) -> bool:
        """Whether every record the API has for this scope is local."""
        return self.held is not None and self.held >= self.record_count


class StorageManager:
    """Inspect, prune, rebuild and compact the database.

    Reached by a caller as `client.storage`. Nothing here runs unless it
    is called, apart from the `max_response_bytes` cap, which
    `ScrydexStorage` applies through `prune` when a connection opens.
    """

    def __init__(self, storage: ScrydexStorage) -> None:
        self._storage = storage

    async def stats(self) -> StorageStats:
        """Return how large the database is, and where the size is.

        Reads ``page_count`` rather than the file, so it answers for an
        in-memory database too.

        Returns
        -------
        `StorageStats`
            The path, the file size in bytes, the response totals and
            the per-table entity totals. An entity table holding no rows
            is left out rather than reported as empty.
        """
        page_count = await self._storage.count("PRAGMA page_count")
        page_size  = await self._storage.count("PRAGMA page_size")

        entities = {}
        for table in await self._entity_tables():
            row = await self._storage.fetchone(
                f"SELECT count(*) AS rows, "
                f"coalesce(sum(length(data)), 0) AS bytes FROM {table}",
            )
            # An aggregate always answers, whatever the table holds.
            assert row is not None
            if row["rows"]:
                entities[table] = (row["rows"], row["bytes"])

        db_path = self._storage._db_path  # naming: ignore[VIS013]
        return StorageStats(
            path      = str(db_path),
            bytes     = page_count * page_size,
            responses = await self._storage.responses.totals(),
            entities  = entities,
        )

    async def coverage(self) -> list[Coverage]:
        """Return one `Coverage` per collection the SDK has swept.

        The rows held are counted now rather than read off the coverage
        row, which stops the figure drifting from the data it describes.

        Returns
        -------
        `list[Coverage]`
            One entry per coverage row, ordered by game, resource and
            expansion.
        """
        held = []
        for row in await self._storage.fetchall(
            "SELECT * FROM scrydex_coverage "
            "ORDER BY tcg, resource, expansion_id",
        ):
            held.append(Coverage(
                tcg          = row["tcg"],
                resource     = row["resource"],
                expansion_id = row["expansion_id"],
                record_count = row["record_count"],
                held         = await self._held(
                    row["tcg"], row["resource"], row["expansion_id"],
                ),
                synced_at    = datetime.fromisoformat(row["synced_at"]),
                features     = frozenset(
                    feature
                    for feature, column in COVERAGE_FLAGS
                    if row[column]
                ),
            ))
        return held

    async def prune(
        self,
        *,
        responses: bool | Literal["all"] = True,
        max_bytes: int | None = None,
        dry_run:   bool = False,
    ) -> PruneReport:
        """Delete response bodies whose records are all entity rows
        already.

        That every record is held is checked and not assumed, so nothing
        already held is lost and nothing deleted was the only copy. It is
        one-way all the same: the page is no longer stored, so a later
        sweep of the same scope pays a credit where a replay would have
        been free, and `reindex` has nothing left to rebuild from.

        Parameters
        ----------
        responses : `bool` | ``"all"``
            `True`, the default, prunes collection bodies, which is
            where the bytes are. ``"all"`` prunes single-record bodies as
            well, and a record body is the only copy of that record as
            the API served it. `False` prunes nothing.
        max_bytes : `int` | `None`
            Stop once the stored bodies fit in this many bytes, oldest
            first, the newest body being the one a resumed sweep is
            about to replay. `None`, the default, prunes everything
            prunable.
        dry_run : `bool`
            Count and measure, and delete nothing. The report is exactly
            what the same call without it would remove. Defaults to
            `False`.

        Returns
        -------
        `PruneReport`
            The rows and body bytes removed, or that would have been.
        """
        if not responses:
            return PruneReport(0, 0)

        rows, freed = [], 0
        total = (await self._storage.responses.totals())[1]

        # Oldest first, so a cap keeps the newest, and so a prune with
        # no cap is in a stable order whatever it ends up deleting.
        #
        # `aclosing` on the listing and not on `windows`: a `max_bytes`
        # cap leaves the loop by `break`, an abandoned async generator
        # holds its cursor open until it is collected, and the delete
        # below writes the very table that cursor is scanning. The
        # cursor belongs to the listing, so that is what has to be shut;
        # `windows` holds no resource of its own.
        async with aclosing(self._storage.responses.stored()) as listing:
            async for window in windows(listing, PRUNE_WINDOW):
                # Read once per loop, which is how a `break` leaves
                # both: `freed` only ever grows, so a window ending
                # under the cap is followed by an outer pass that ends
                # under it too, before the next window's predicate is
                # paid for.
                if max_bytes is not None and total - freed <= max_bytes:
                    break
                held = await self._held_keys(
                    window, singles=responses == "all",
                )
                for row in window:
                    if max_bytes is not None and total - freed <= max_bytes:
                        break
                    if row["request_key"] in held:
                        rows.append(row["request_key"])
                        freed += row["bytes"]

        if not rows or dry_run:
            LOG.debug(
                "prune would remove %d response(s), %d bytes",
                len(rows), freed,
            )
            return PruneReport(len(rows), freed)

        async with self._storage.transaction():
            deleted = await self._storage.responses.delete_keys(rows)

        LOG.info("pruned %d response(s), %d bytes", deleted, freed)
        return PruneReport(deleted, freed)

    async def reindex(self, tcg: TCG | str | None = None) -> int:
        """Rebuild the entity rows from the stored bodies, for no credit.

        The repair for a table emptied, refused by a schema check or
        written before the SDK learned a field. Nothing here touches the
        network, and nothing is dropped first: a body the SDK can no
        longer account for leaves the row it wrote last time alone.

        Not the inverse of `prune`, which takes the bodies this reads: a
        scope pruned has nothing left here to rebuild from. Committed in
        batches of `REINDEX_BATCH`, so an interrupted rebuild costs a
        second pass and no credits.

        Parameters
        ----------
        tcg : `TCG` | `str` | `None`
            One game's tables, or every game's when `None`, the
            default.

        Returns
        -------
        `int`
            How many entity rows were written. Cards carry their whole
            expansion, so a card row writes an expansion row too and is
            counted once.
        """
        only    = TCG(tcg) if tcg is not None else None
        written = 0
        batch: list[tuple[str, aiosqlite.Row]] = []

        # One streaming pass, carrying the bodies, rather than a
        # primary-key lookup for each body the listing names.
        async with aclosing(
            self._storage.responses.stored(tcg=only, with_body=True),
        ) as listing:
            async for row in listing:
                route = route_for(row["path"])
                if route is None:
                    continue
                batch.append((route[0], row))
                if len(batch) == REINDEX_BATCH:
                    written += await self._rebuild(batch)
                    batch.clear()

        if batch:
            written += await self._rebuild(batch)

        LOG.info("reindexed %d entity row(s)", written)
        return written

    async def clear(self, *, tcg: TCG | str | None = None) -> int:
        """Delete everything the database holds for a game, both
        stores.

        The bodies go with the rows, so there is nothing left for
        `reindex` to rebuild from and every record cleared is a record
        bought again.

        Parameters
        ----------
        tcg : `TCG` | `str` | `None`
            One game, or `None` for every game, every stored
            response and every coverage row. The metadata row stays,
            saying which SDK and API version wrote the file.

        Returns
        -------
        `int`
            How many rows were deleted, across every table touched.
        """
        only    = TCG(tcg) if tcg is not None else None
        deleted = 0

        async with self._storage.transaction():
            for table in await self._entity_tables(only):
                cursor = await self._storage.execute(f"DELETE FROM {table}")
                deleted += cursor.rowcount

            deleted += await self._storage.responses.delete_tcg(only)

            cursor = await self._storage.execute(
                "DELETE FROM scrydex_coverage"
                + (" WHERE tcg = ?" if only else ""),
                (only.value,) if only else (),
            )
            deleted += cursor.rowcount

        LOG.info("cleared %d row(s) of %s", deleted, only or "every game")
        return deleted

    async def vacuum(self) -> int:
        """Rewrite the file without its free pages, and return the bytes
        reclaimed.

        SQLite does not hand freed pages back to the filesystem, so until
        this runs a pruned database is still the size of its high-water
        mark. Never implicit: a vacuum rewrites the whole file and needs
        free disk space to match it.

        Returns
        -------
        `int`
            How many bytes the file shrank by. `0` if there was nothing
            to reclaim.
        """
        before = await self.stats()
        conn   = await self._storage.connection()

        # `VACUUM` is refused inside a transaction, so it cannot go
        # through `transaction()`, but it must still be the only writer,
        # which is the lock that block takes. The commit is what leaves
        # no implicit transaction open for it to be refused by.
        async with self._storage._writing:  # naming: ignore[VIS013]
            await conn.commit()
            await conn.execute("VACUUM")

        after     = await self.stats()
        reclaimed = max(before.bytes - after.bytes, 0)
        LOG.info("vacuum reclaimed %d bytes", reclaimed)
        return reclaimed

    # Internals

    def _entities(
        self, prefix: str,
    ) -> tuple[CardRepository[Any], ExpansionRepository[Any]]:
        """Return both entity write paths of one game, without the
        game.

        `upsert_card` and `upsert_expansion` need a table prefix and no
        model, so a rebuild runs on the repositories unbound to a model.
        The two come back together because a rebuild routes cards and
        expansions off the same body: the card repository already holds
        the expansion one its own writes ride along to.

        Parameters
        ----------
        prefix : `str`
            The table prefix, composed from `TCG.package` and never a
            caller's string: it reaches SQL by f-string, SQLite taking
            no parameter in place of a table name.

        Returns
        -------
        `tuple[CardRepository[Any], ExpansionRepository[Any]]`
            A card repository bound to that prefix, and the expansion
            repository it holds.
        """
        connection                 = self._storage.connection
        cards: CardRepository[Any] = CardRepository(
            connection, prefix,
        )
        return cards, cards.expansions

    def _products(self, prefix: str) -> ProductRepository[Any]:
        """Return the product write path of one game, without the
        game.

        `upsert_product` needs a table prefix and no model, so a rebuild
        runs on the generic repository.

        Parameters
        ----------
        prefix : `str`
            The table prefix, composed from `TCG.package` and never a
            caller's string: it reaches SQL by f-string, SQLite taking
            no parameter in place of a table name.

        Returns
        -------
        `ProductRepository[Any]`
            A repository bound to that prefix.
        """
        connection                       = self._storage.connection
        products: ProductRepository[Any] = ProductRepository(
            connection, prefix,
        )
        return products

    async def _entity_tables(
        self, tcg: TCG | None = None,
    ) -> list[str]:
        """Return every entity table present, of one game or of all of
        them.

        An entity table is one named for a game that has a ``data``
        column, which is the shape this layer knows: one row per entity,
        the payload as JSON. A table left behind by an older schema is
        named for a game and is not one of these, so it is neither
        summed nor cleared.

        Parameters
        ----------
        tcg : `TCG` | `None`
            One game's tables, or every game's when `None`, the
            default.

        Returns
        -------
        `list[str]`
            The table names, in name order.
        """
        prefixes = tuple(
            f"scrydex_{member.package}_"
            for member in ((tcg,) if tcg else TCG)
        )
        rows = await self._storage.fetchall(
            "SELECT name FROM sqlite_master AS table_ "
            "WHERE type = 'table' AND EXISTS ("
            "    SELECT 1 FROM pragma_table_info(table_.name)"
            "     WHERE name = 'data'"
            ") ORDER BY name",
        )
        return [
            row["name"] for row in rows
            if row["name"].startswith(prefixes)
        ]

    async def _held(
        self, tcg: str, resource: str, expansion_id: str,
    ) -> int | None:
        """Return how many rows the database holds for one coverage row's
        scope.

        Parameters
        ----------
        tcg : `str`
            The coverage row's game.
        resource : `str`
            The coverage row's resource.
        expansion_id : `str`
            The coverage row's expansion, or `""` for a collection
            spanning the game.

        Returns
        -------
        `int` | `None`
            The row count, or `None` for a game and resource this
            module cannot route, which is not the same as zero. A
            listings scope is the standing case.
        """
        table = table_for(tcg, resource)
        if table is None:
            return None
        if expansion_id:
            return await self._storage.count(
                f"SELECT count(*) FROM {table} WHERE expansion_id = ?",
                (expansion_id,),
            )
        return await self._storage.count(f"SELECT count(*) FROM {table}")

    async def _rebuild(
        self, batch: Sequence[tuple[str, aiosqlite.Row]],
    ) -> int:
        """Write one batch of stored bodies back into their entity
        tables, in one transaction, and return how many rows went in.

        Parameters
        ----------
        batch : `Sequence[tuple[str, aiosqlite.Row]]`
            Each pair is the entity table the body's records are rows in,
            routed by the caller, and the row the body came in on.

        Returns
        -------
        `int`
            How many entity rows were written.
        """
        written = 0
        async with self._storage.transaction():
            for table, row in batch:
                response = ScrydexResponse(
                    path       = row["path"],
                    params     = row["params"],
                    body       = row["body"],
                    fetched_at = datetime.fromisoformat(row["fetched_at"]),
                )
                data    = response.data
                records = data if isinstance(data, list) else [data]
                prefix  = table.rsplit("_", 1)[0]
                cards, expansions = self._entities(prefix)
                products = self._products(prefix)

                for record in records:
                    try:
                        if table.endswith("_cards"):
                            await cards.upsert_card(
                                response.stamp(record, "expansion"),
                            )
                        elif table.endswith("_products"):
                            await products.upsert_product(
                                response.stamp(record, "expansion"),
                            )
                        else:
                            await expansions.upsert_expansion(
                                response.stamp(record),
                            )
                    except (KeyError, TypeError):
                        # A body of a shape this release cannot account
                        # for. It stays where it is, so a later release
                        # that can read it still gets it for free.
                        LOG.warning(
                            "skipped an unreadable record of %s",
                            row["request_key"],
                        )
                        continue
                    written += 1
        return written

    async def _held_keys(
        self, rows: Sequence[aiosqlite.Row], *, singles: bool,
    ) -> set[str]:
        """Return which of these bodies have every record held as an
        entity row.

        The predicate `prune` deletes on, asked of a window of keys
        rather than one at a time: one statement per entity table and
        body shape the window routes to. The routing stays in Python,
        because a ``path LIKE`` in SQL would be a second copy of the
        decision `route_for` already makes, free to be looser than the
        first, and a looser predicate deletes a paid-for body there is
        nothing left to replay.

        Parameters
        ----------
        rows : `Sequence[aiosqlite.Row]`
            The window of stored responses to ask about.
        singles : `bool`
            Whether to ask about single-record bodies as well as
            collection bodies.

        Returns
        -------
        `set[str]`
            The request keys whose every record is held. A body this
            layer cannot account for, and a single-record body when
            `singles` is `False`, are not asked about and so are never
            in the result.
        """
        groups: dict[tuple[str, bool], list[str]] = {}
        for row in rows:
            route = route_for(row["path"])
            if route is None:
                continue
            if not route[1] and not singles:
                continue
            groups.setdefault(route, []).append(row["request_key"])

        held: set[str] = set()
        for (table, collection), keys in groups.items():
            query = RECORDS_HELD if collection else RECORD_HELD
            held.update(row["request_key"] for row in (
                await self._storage.fetchall(
                    query.format(
                        table=table, keys=", ".join("?" * len(keys)),
                    ),
                    keys,
                )
            ))
        return held
