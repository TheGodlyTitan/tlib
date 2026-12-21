from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import asynccontextmanager
from importlib.resources import files
import logging
import asyncio

import aiosqlite

from scrydex.__about__ import __version__ as SDK_VERSION
from scrydex.lib import TCG

from .repositories import (
    ResponseRepository,
    CoverageRepository,
    Repository,
)
from .migrations import (
    SCHEMA_VERSION,
    upgrade,
)
from .manager import StorageManager

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path


__all__ = (
    "ScrydexStorage",
)


LOG = logging.getLogger(__name__)


API_VERSION = "v1"
"""The API version the stored responses belong to."""

# Load order matters: metadata first, then the tables that belong to no
# game, then the entity tables of each `TCG` in turn.
SHARED_SCHEMA = ("metadata.sql", "responses.sql", "coverage.sql")

ENTITY_SCHEMA = "entities.sql"
"""The schema file for the entity tables every game has, rendered once
per `TCG`.

A game with a table no other game has keeps a ``<package>.sql`` of
its own, loaded after this one.
"""

PREFIX = "{prefix}"
"""What `ENTITY_SCHEMA` spells a table prefix as, before substitution."""


class ScrydexStorage(Repository):
    """The aiosqlite connection, the schema, the transactions and the two
    tables that belong to no game.

    The entity tables are read and written by each game's own
    repository, which is handed `connection` and nothing else.

    The connection opens on first use rather than in `__init__`, opening
    an aiosqlite one being an `await`, so a database that cannot be read
    or that a migration refuses raises on the first query.

    Parameters
    ----------
    db_path : `Path` | `str`
        Where the database file lives. ``":memory:"`` opens one that
        dies with the object.
    local : `bool`
        Whether the database is all there will ever be, which decides
        what `CoverageRepository` may claim. Defaults to `False`.
    max_response_bytes : `int` | `None`
        Ceiling in bytes on the stored response bodies, applied once by
        `StorageManager.prune` when the connection opens. `None`, the
        default, caps nothing.

    Attributes
    ----------
    responses : `ResponseRepository`
        The stored response bodies.
    coverage : `CoverageRepository`
        Which collections have been swept whole.
    manage : `StorageManager`
        The size, prune, rebuild and compaction surface, reached by a
        caller as `client.storage`.
    """

    def __init__(
        self,
        db_path:            Path | str,
        *,
        local:              bool = False,
        max_response_bytes: int | None = None,
    ) -> None:
        # The queries run against the connection this object opens.
        super().__init__(self.connection)
        self._db_path = db_path
        # Applied in exactly one place, the first time a connection
        # opens: an SDK whose point is not paying twice does not delete
        # rows on a schedule the caller cannot see.
        self._max_response_bytes = max_response_bytes
        self._conn: aiosqlite.Connection | None = None
        # Two coroutines reaching an unopened database must not both open
        # it: the loser's connection would be dropped unclosed, and for
        # `:memory:` it would be a different database.
        self._opening = asyncio.Lock()
        # One connection is one implicit SQLite transaction, so two
        # overlapping `transaction()` blocks would share it: whichever
        # left first would commit the other's half-written work, and a
        # rollback would throw it away.
        self._writing  = asyncio.Lock()
        self.responses = ResponseRepository(self.connection)
        self.manage    = StorageManager(self)
        # `local` travels no further than here: the only part of the
        # database that cares whether anything can still be fetched into
        # it is the one that answers whether a collection is whole.
        self.coverage = CoverageRepository(self.connection, local=local)

    # ── Connection ───────────────────────────────────────────────────────────

    async def connection(self) -> aiosqlite.Connection:
        """Return the open connection, opening and migrating it if it is
        not.

        Idempotent, and safe to await from anywhere: the connection is
        published only once the schema and the metadata are in place, so
        a second caller either waits here or is handed a database fit to
        query.

        Returns
        -------
        `aiosqlite.Connection`
            The one connection this object owns.
        """
        if self._conn is not None:
            return self._conn

        async with self._opening:
            if self._conn is None:
                LOG.debug("opening database %s", self._db_path)
                conn             = await aiosqlite.connect(self._db_path)
                conn.row_factory = aiosqlite.Row
                await conn.execute("PRAGMA foreign_keys = ON")
                try:
                    await self._init_schema(conn)
                    await self._init_metadata(conn)
                except BaseException:
                    # A refused database leaves no thread behind.
                    await conn.close()
                    raise
                self._conn = conn
                # After the connection is published, because the prune
                # queries run through it, and inside the lock, so one of
                # two racing callers does the trimming. Only prunable
                # bodies go, so a cap below what the database holds
                # unreclaimably leaves the file over it.
                if self._max_response_bytes is not None:
                    await self.manage.prune(
                        max_bytes = self._max_response_bytes,
                    )

        return self._conn

    # ── Schema ───────────────────────────────────────────────────────────────

    async def _init_schema(self, conn: aiosqlite.Connection) -> None:
        """Bring the database up to `SCHEMA_VERSION`, building it if it
        is not there at all.

        `migrations.upgrade` runs the steps this file has not, each in
        its own transaction with the stamp that records it, so a file
        already current runs none of them. The schema itself still loads
        unconditionally afterwards, ``CREATE TABLE IF NOT EXISTS`` being
        what puts back a table something outside the SDK took away, and
        what creates every table of a new file.

        Parameters
        ----------
        conn : `aiosqlite.Connection`
            The connection to migrate, not yet published. Must not be
            inside a transaction.

        Raises
        ------
        `StorageMigrationError`
            If the file was written by a newer release, or a step
            refuses it or fails.
        """
        await upgrade(conn)
        await self._load_schema(conn)

    async def _load_schema(self, conn: aiosqlite.Connection) -> None:
        """Create every table and index the SDK owns that is missing."""
        schema_dir = files(__package__) / "schema"

        for name in SHARED_SCHEMA:
            await conn.executescript(
                (schema_dir / name).read_text(encoding="utf-8"),
            )

        entities = (schema_dir / ENTITY_SCHEMA).read_text(encoding="utf-8")
        for tcg in TCG:
            # The prefix is `TCG.package`'s, which is also what every
            # repository declares as its `table_prefix` -- the two have to
            # spell the same string, and test_schema.py is what says so.
            await conn.executescript(
                entities.replace(PREFIX, f"scrydex_{tcg.package}"),
            )
            # A game with tables of its own has a file named for it.
            # Most do not, and a missing file is the normal case.
            own = schema_dir / f"{tcg.package}.sql"
            if own.is_file():
                await conn.executescript(own.read_text(encoding="utf-8"))

    async def _init_metadata(self, conn: aiosqlite.Connection) -> None:
        """Record which SDK, API and schema generation last wrote the
        file.

        Discards every stored response if the API version changed. The
        schema stamp here is a mirror of ``PRAGMA user_version``, which
        `migrations.upgrade` has already written: it is kept because an
        older release reads this row and nothing else to tell that a
        newer one wrote the file.

        Parameters
        ----------
        conn : `aiosqlite.Connection`
            The connection to stamp.
        """
        await conn.execute(
            "INSERT OR IGNORE INTO scrydex_metadata "
            "(id, sdk_version, api_version, schema_version) "
            "VALUES (1, ?, ?, ?)",
            (SDK_VERSION, API_VERSION, SCHEMA_VERSION),
        )

        async with conn.execute(
            "SELECT sdk_version, api_version, schema_version "
            "FROM scrydex_metadata WHERE id = 1",
        ) as cursor:
            row = await cursor.fetchone()

        # The row was just inserted if it was not already there.
        assert row is not None

        if row["api_version"] != API_VERSION:
            await self._discard_responses(conn, row["api_version"])

        if (
            row["sdk_version"], row["api_version"], row["schema_version"],
        ) != (SDK_VERSION, API_VERSION, SCHEMA_VERSION):
            await conn.execute(
                "UPDATE scrydex_metadata SET sdk_version = ?, "
                "api_version = ?, schema_version = ? WHERE id = 1",
                (SDK_VERSION, API_VERSION, SCHEMA_VERSION),
            )

        await conn.commit()

    async def _discard_responses(
        self, conn: aiosqlite.Connection, was: str,
    ) -> None:
        """Drop every stored response, the API version having changed.

        Parameters
        ----------
        conn : `aiosqlite.Connection`
            The connection to clear.
        was : `str`
            The API version the file was last written by, reported in
            the log.
        """
        discarded = await conn.execute("DELETE FROM scrydex_responses")
        LOG.warning(
            "API version changed from %s to %s: discarded %d stored "
            "response(s), which later lookups will pay to re-request",
            was, API_VERSION, discarded.rowcount,
        )

    # ── Lifecycle ────────────────────────────────────────────────────────────

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[None]:
        """Commit on the way out, and roll back if the body raised.

        One block at a time, and not re-entrant: a `transaction()` inside
        a `transaction()` deadlocks. A body that awaits the API holds
        every other writer behind it.
        """
        conn = await self.connection()
        async with self._writing:
            try:
                yield
            except BaseException:
                await conn.rollback()
                raise
            else:
                await conn.commit()

    async def close(self) -> None:
        """Close the connection, if one was ever opened."""
        if self._conn is not None:
            await self._conn.close()
            self._conn = None
