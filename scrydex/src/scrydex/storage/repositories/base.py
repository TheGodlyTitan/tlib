from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta
import math

from scrydex.utils import utcnow

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        AsyncGenerator,
        Awaitable,
        Iterable,
        Callable,
        Sequence,
    )
    import aiosqlite


__all__ = (
    "fresh_filter",
    "Repository",
)


def fresh_filter(ttl: float, column: str = "fetched_at") -> str:
    """Return a ``WHERE`` fragment narrowing a read to rows younger than
    `ttl` seconds.

    The cutoff is computed per read rather than per repository, because a
    client left open for an hour must expire what it stored at the start
    of it. It is interpolated rather than bound, every read here building
    its ``WHERE`` clause by concatenation and the value being one the SDK
    derives from its own clock. The stored timestamps are aware UTC
    `datetime.isoformat` strings, so every one carries the same offset
    and the comparison is lexicographic.

    Parameters
    ----------
    ttl : `float`
        How many seconds old a row may be and still be read. Infinity
        narrows nothing, which is what keeps a filled database free.
    column : `str`
        The timestamp column to compare. Interpolated like the cutoff,
        and a class constant at each call site rather than anything a
        caller names. Defaults to ``"fetched_at"``.

    Returns
    -------
    `str`
        The fragment, beginning with ``" AND "``. Empty when `ttl` is
        infinite, so a row older than a finite TTL reads as absent and
        the retrieval that wanted it pays once to replace it.
    """
    if math.isinf(ttl):
        return ""
    cutoff = (utcnow() - timedelta(seconds=ttl)).isoformat()
    return f" AND {column} >= '{cutoff}'"


class Repository:
    """The five queries every repository runs, against one connection.

    Transactions belong to the caller, and are taken with
    `ScrydexStorage.transaction`.

    Parameters
    ----------
    connection : `Callable[[], Awaitable[aiosqlite.Connection]]`
        The opener rather than an open connection, because opening one
        is an `await` and a repository is built synchronously with its
        namespace.
    ttl : `float`
        How many seconds a stored row stays valid. Defaults to infinity,
        which is what keeps a filled database free; `fresh_filter` is
        what a subclass narrows each read by.
    """

    def __init__(
        self,
        connection: Callable[[], Awaitable[aiosqlite.Connection]],
        ttl:        float = math.inf,
    ) -> None:
        self._connection = connection
        self._ttl        = ttl

    async def execute(
        self, sql: str, params: Sequence[Any] = (),
    ) -> aiosqlite.Cursor:
        """Run a statement and return its cursor.

        Parameters
        ----------
        sql : `str`
            The statement to run.
        params : `Sequence[Any]`
            Values to bind. Defaults to none.

        Returns
        -------
        `aiosqlite.Cursor`
            The cursor, left open for the caller to read.
        """
        conn = await self._connection()
        return await conn.execute(sql, params)

    async def fetchone(
        self, sql: str, params: Sequence[Any] = (),
    ) -> aiosqlite.Row | None:
        """Return the first row a query matched, or `None` for none.

        Parameters
        ----------
        sql : `str`
            The query to run.
        params : `Sequence[Any]`
            Values to bind. Defaults to none.

        Returns
        -------
        `aiosqlite.Row` | `None`
            The first row, or `None` if the query matched nothing.
        """
        conn = await self._connection()
        async with conn.execute(sql, params) as cursor:
            return await cursor.fetchone()

    async def fetchall(
        self, sql: str, params: Sequence[Any] = (),
    ) -> Iterable[aiosqlite.Row]:
        """Return every row a query matched, read into memory first.

        Parameters
        ----------
        sql : `str`
            The query to run.
        params : `Sequence[Any]`
            Values to bind. Defaults to none.

        Returns
        -------
        `Iterable[aiosqlite.Row]`
            Every matching row. Empty if the query matched nothing.
        """
        conn = await self._connection()
        async with conn.execute(sql, params) as cursor:
            return await cursor.fetchall()

    async def count(self, sql: str, params: Sequence[Any] = ()) -> int:
        """Return the one number an aggregate query answers with.

        Parameters
        ----------
        sql : `str`
            The aggregate query to run.
        params : `Sequence[Any]`
            Values to bind. Defaults to none.

        Returns
        -------
        `int`
            The first column of the one row an aggregate returns.
        """
        conn = await self._connection()
        async with conn.execute(sql, params) as cursor:
            row = await cursor.fetchone()
        # An aggregate always answers, whatever the table holds.
        assert row is not None
        return row[0]

    async def stream(
        self, sql: str, params: Sequence[Any] = (),
    ) -> AsyncGenerator[aiosqlite.Row, None]:
        """Yield rows as they are read, rather than collecting them
        first.

        The cursor stays open for the length of the loop, so a caller
        that writes to the table collects its rows and writes after it.

        Parameters
        ----------
        sql : `str`
            The query to run.
        params : `Sequence[Any]`
            Values to bind. Defaults to none.

        Yields
        ------
        `aiosqlite.Row`
            Each matching row. Yields nothing if none match.
        """
        conn = await self._connection()
        async with conn.execute(sql, params) as cursor:
            async for row in cursor:
                yield row
