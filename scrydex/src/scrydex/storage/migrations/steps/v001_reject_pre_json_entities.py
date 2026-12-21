"""Refuse a database written before entities became JSON.

The old column-per-field tables would otherwise survive the schema load
and fail on the first insert, reporting a missing column and nothing
about why. Nothing is dropped.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.errors import StorageError
from scrydex.lib import TCG

from ..migration import (
    Migration,
    columns,
)

if TYPE_CHECKING:
    import aiosqlite


__all__ = (
    "MIGRATION",
)


async def apply(conn: aiosqlite.Connection) -> None:
    """Raise if any cards table lacks a ``data`` column.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to inspect.

    Raises
    ------
    `StorageError`
        If a cards table exists without a ``data`` column.
    """
    for tcg in TCG:
        table = f"scrydex_{tcg.package}_cards"
        held  = await columns(conn, table)
        if held and "data" not in held:
            raise StorageError(
                f"this database predates the JSON entity tables: "
                f"{table} has no 'data' column. The entity tables "
                f"are derived, so nothing has to be bought again: "
                f"drop them and call client.storage.reindex(), "
                f"which refills them from the stored response "
                f"bodies at no credit cost. "
                f"scripts/rebuild_entities.py does both on a copy "
                f"of the file. Deleting the database starts clean "
                f"and pays for all of it a second time.",
            )


MIGRATION = Migration(1, "reject pre-JSON entity tables", apply)
