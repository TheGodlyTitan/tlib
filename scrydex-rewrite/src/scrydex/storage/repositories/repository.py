from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import asynccontextmanager, contextmanager, suppress
import sqlite3

from scrydex.errors import StorageError

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        AsyncGenerator,
        AsyncIterator,
        Awaitable,
        Callable,
        Iterable,
        Iterator,
        Sequence,
    )
    import aiosqlite


__all__ = (
    "Repository",
    "database_errors",
)


@contextmanager
def database_errors() -> Iterator[None]:
    """Raise SQLite's own failures, such as a locked file, as this SDK's.

    A broken constraint and a misused connection stay as they are.
    """
    try:
        yield
    except (sqlite3.IntegrityError, sqlite3.ProgrammingError):
        raise
    except sqlite3.DatabaseError as exc:
        raise StorageError(f"the database cannot be used: {exc}") from exc


class Repository:
    """The queries every repository runs, against one connection.

    Writes belong inside the caller's `ScrydexStorage.transaction`.

    Parameters
    ----------
    connection : `Callable[[], Awaitable[aiosqlite.Connection]]`
        Returns the connection, opening it on the first call.
    """

    def __init__(
        self,
        connection: Callable[[], Awaitable[aiosqlite.Connection]],
    ) -> None:
        self._connection = connection

    @asynccontextmanager
    async def translated(self) -> AsyncIterator[None]:
        """Raise the database's errors as this SDK's.

        Raises
        ------
        `LibraryError`
            If the storage was closed meanwhile.
        `StorageError`
            If the file cannot be used.
        """
        try:
            with database_errors():
                yield
        except (ValueError, sqlite3.ProgrammingError):
            # What a closed connection raises. Asking for it again says so
            # if that is the cause.
            await self._connection()
            raise

    async def execute(
        self, sql: str, binds: Sequence[Any] = (),
    ) -> aiosqlite.Cursor:
        """Run a statement and return its cursor."""
        conn = await self._connection()
        async with self.translated():
            return await conn.execute(sql, binds)

    async def fetchone(
        self, sql: str, binds: Sequence[Any] = (),
    ) -> aiosqlite.Row | None:
        """Return the first row matched, or `None`."""
        conn = await self._connection()
        async with self.translated(), conn.execute(sql, binds) as cursor:
            return await cursor.fetchone()

    async def fetchall(
        self, sql: str, binds: Sequence[Any] = (),
    ) -> Iterable[aiosqlite.Row]:
        """Return every row matched."""
        conn = await self._connection()
        async with self.translated(), conn.execute(sql, binds) as cursor:
            return await cursor.fetchall()

    async def scalar(self, sql: str, binds: Sequence[Any] = ()) -> int:
        """Return the one number an aggregate answers with."""
        row = await self.fetchone(sql, binds)
        assert row is not None
        return int(row[0])

    async def stream(
        self, sql: str, binds: Sequence[Any] = (),
    ) -> AsyncGenerator[aiosqlite.Row, None]:
        """Yield rows as they are read.

        The cursor stays open until the generator is closed, so a caller
        that may stop early must close it.
        """
        conn = await self._connection()
        async with self.translated():
            cursor = await conn.execute(sql, binds)
            try:
                async for row in cursor:
                    yield row
            finally:
                # Closing the connection has already closed the cursor.
                with suppress(ValueError, sqlite3.ProgrammingError):
                    await cursor.close()
