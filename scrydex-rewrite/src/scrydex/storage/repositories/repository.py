from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        AsyncGenerator,
        Awaitable,
        Callable,
        Iterable,
        Sequence,
    )
    import aiosqlite


__all__ = (
    "Repository",
)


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

    async def execute(
        self, sql: str, binds: Sequence[Any] = (),
    ) -> aiosqlite.Cursor:
        """Run a statement and return its cursor."""
        conn = await self._connection()
        return await conn.execute(sql, binds)

    async def fetchone(
        self, sql: str, binds: Sequence[Any] = (),
    ) -> aiosqlite.Row | None:
        """Return the first row matched, or `None`."""
        conn = await self._connection()
        async with conn.execute(sql, binds) as cursor:
            return await cursor.fetchone()

    async def fetchall(
        self, sql: str, binds: Sequence[Any] = (),
    ) -> Iterable[aiosqlite.Row]:
        """Return every row matched."""
        conn = await self._connection()
        async with conn.execute(sql, binds) as cursor:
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
        async with conn.execute(sql, binds) as cursor:
            async for row in cursor:
                yield row
