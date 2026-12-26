from __future__ import annotations
from typing import TYPE_CHECKING, Any
from contextlib import asynccontextmanager
import asyncio
import logging

import aiosqlite

from scrydex.__about__ import __version__ as SDK_VERSION
from scrydex.errors import LibraryError

from .manager import StorageManager
from .repositories import (
    CardRepository,
    CoverageRepository,
    MarkRepository,
    Repository,
    ResponseRepository,
    database_errors,
)
from .schema import prepare_schema
from .tables import table_prefix

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Collection, Sequence
    from pathlib import Path
    from scrydex.account import Feature
    from scrydex.lib import TCG


__all__ = (
    "API_VERSION",
    "ScrydexStorage",
)


LOG = logging.getLogger(__name__)

API_VERSION = "v1"
"""The API version the stored bodies were answered by."""

LOCK_TIMEOUT = 30.0
"""Seconds to wait for another process to finish writing. An answer that
cannot be stored is a credit lost."""


class ScrydexStorage(Repository):
    """The connection, its transactions, and the tables of no single game.

    The file is opened by the first query, so a file that cannot be used
    raises there and not here.

    Parameters
    ----------
    path : `Path` | `str`
        The database file. ``":memory:"`` lasts as long as the object.
    local : `bool`
        Whether nothing can be fetched, as `CoverageRepository` takes it.
    max_response_bytes : `int` | `None`
        Prune the oldest bodies down to this many bytes on opening. Bodies
        that `StorageManager.prune` must keep can leave it over.

    Attributes
    ----------
    responses : `ResponseRepository`
        The stored bodies.
    coverage : `CoverageRepository`
        Which collections were read whole.
    manage : `StorageManager`
        What a caller reaches as ``client.storage``.
    marks : `MarkRepository`
        When data was marked stale.
    """

    def __init__(
        self,
        path:               Path | str,
        *,
        local:              bool = False,
        max_response_bytes: int | None = None,
    ) -> None:
        super().__init__(self.connection)
        self.path       = path
        self._max_bytes = max_response_bytes
        self._conn: aiosqlite.Connection | None = None
        self._closed = False
        # Two callers must not both open the file.
        self._opening  = asyncio.Lock()
        # One connection is one transaction, so writers take turns.
        self._writing  = asyncio.Lock()
        self.responses = ResponseRepository(self.connection)
        self.coverage  = CoverageRepository(self.connection, local=local)
        self.marks     = MarkRepository(self.connection)
        self.manage    = StorageManager(self)

    async def connection(self) -> aiosqlite.Connection:
        """Return the connection, opening the file if it is closed.

        Raises
        ------
        `StorageMigrationError`
            If the file is not one this release can use.
        `StorageError`
            If the file cannot be opened.
        `LibraryError`
            If the storage was closed.
        """
        if self._conn is not None:
            return self._conn

        async with self._opening:
            self._check_open()
            if self._conn is None:
                with database_errors():
                    self._conn = await self._open()
                if self._max_bytes is not None:
                    await self.manage.prune(max_bytes=self._max_bytes)
            return self._conn

    def _check_open(self) -> None:
        """Raise `LibraryError` if the storage was closed."""
        if self._closed:
            raise LibraryError("the client is closed; build a new one")

    async def _open(self) -> aiosqlite.Connection:
        LOG.debug("opening database %s", self.path)
        conn = await aiosqlite.connect(self.path, timeout=LOCK_TIMEOUT)
        try:
            conn.row_factory = aiosqlite.Row
            await prepare_schema(conn)
            # A client still reading then blocks no other client's writes.
            await conn.execute("PRAGMA journal_mode = WAL")
            await self._stamp_versions(conn)
        except BaseException:
            await conn.close()
            raise
        return conn

    async def _stamp_versions(self, conn: aiosqlite.Connection) -> None:
        """Record who writes the file, and drop another API version's bodies.
        """
        dropped = await conn.execute(
            "DELETE FROM scrydex_responses WHERE api_version != ?",
            (API_VERSION,),
        )
        if dropped.rowcount:
            LOG.warning(
                "discarded %d response(s) stored for another API version",
                dropped.rowcount,
            )
        await conn.execute(
            "INSERT OR REPLACE INTO scrydex_metadata "
            "(id, sdk_version, api_version) VALUES (1, ?, ?)",
            (SDK_VERSION, API_VERSION),
        )
        await conn.commit()

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[None]:
        """Commit on the way out, or roll back if anything raised.

        Writers wait for each other, so nothing inside may await the API or
        open a second transaction, which would wait for itself.
        """
        conn = await self.connection()
        async with self._writing, self.translated():
            self._check_open()
            # `BEGIN` is inside too: a caller cancelled while it runs leaves
            # a transaction behind otherwise.
            try:
                # Now, so a writer in another process cannot come between.
                await conn.execute("BEGIN IMMEDIATE")
                yield
                await conn.commit()
            except BaseException:
                await conn.rollback()
                raise

    async def mark_stale(
        self, tcg: TCG, expansion_ids: Sequence[str], feature: Feature,
    ) -> int:
        """Stop what is held of these expansions answering for a feature.

        Returns
        -------
        `int`
            How many cards were marked.
        """
        prefix = table_prefix(tcg)
        cards  = CardRepository[Any](self.connection, prefix)
        async with self.transaction():
            await self.marks.add(prefix, expansion_ids, feature)
            marked = await cards.mark_stale(expansion_ids, (feature,))
            await self.coverage.mark_stale(tcg, expansion_ids, (feature,))
        LOG.debug(
            "marked %s stale on %d %s card(s)", feature, marked, tcg.package,
        )
        return marked

    async def apply_marks(
        self, prefix: str, ids: Collection[str], since: int,
    ) -> None:
        """Mark cards just written with what went stale after a mark.

        An answer can be built before an event and arrive after it, and
        would then count as up to date.

        Parameters
        ----------
        prefix : `str`
            What the game's tables are named with.
        since : `int`
            The newest mark when the request was sent.
        """
        cards = CardRepository[Any](self.connection, prefix)
        for expansion_id, feature in await self.marks.since(prefix, since):
            await cards.mark_stale([expansion_id], (feature,), ids)

    async def vacuum(self) -> None:
        """Rewrite the file without its free pages, as the only writer."""
        conn = await self.connection()
        async with self._writing, self.translated():
            self._check_open()
            await conn.execute("VACUUM")

    async def close(self) -> None:
        """Close the file once the current writer is done."""
        async with self._opening, self._writing:
            self._closed = True
            if self._conn is not None:
                conn, self._conn = self._conn, None
                await conn.close()
