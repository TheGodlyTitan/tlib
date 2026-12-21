"""What a schema change is, and what the steps use to inspect a file."""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
    )
    import aiosqlite


__all__ = (
    "Migration",
    "columns",
)


@dataclass(frozen=True, slots=True)
class Migration:
    """One schema change.

    Attributes
    ----------
    version : `int`
        The generation this step brings a file up to. Matches the
        number in its module's name.
    name : `str`
        What the step does, logged at `INFO` when it runs.
    apply : `Callable[[aiosqlite.Connection], Awaitable[None]]`
        The step itself. Runs inside a transaction the runner opens and
        commits, so it neither begins nor commits one of its own.
    """

    version: int
    name: str
    apply: Callable[[aiosqlite.Connection], Awaitable[None]]


async def columns(conn: aiosqlite.Connection, table: str) -> frozenset[str]:
    """Return the names of a table's columns.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to inspect.
    table : `str`
        The table's name. Interpolated, so only ever a name the SDK
        wrote, never one from outside.

    Returns
    -------
    `frozenset` [`str`]
        The column names, or an empty set if the table does not exist.
    """
    async with conn.execute(f"PRAGMA table_info({table})") as cursor:
        # By position, not by key, so this works with any row factory.
        return frozenset(row[1] for row in await cursor.fetchall())