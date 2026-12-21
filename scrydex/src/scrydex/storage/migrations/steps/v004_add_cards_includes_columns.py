"""Give an existing cards table the columns that record what a row
carries.

The rows already there get 0, which is the truth about them: they were
fetched before the SDK asked for the fields. A retrieval wanting one
reads past such a row and pays once to fill it in.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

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


LOG = logging.getLogger(__name__)

INCLUDES_COLUMNS = (
    "includes_graded_prices",
    "includes_pop_report",
    "includes_raw_prices",
)
"""The columns recording which optional blocks a stored card carries."""


async def apply(conn: aiosqlite.Connection) -> None:
    """Add each missing ``includes_*`` column to every cards table.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to migrate.
    """
    for tcg in TCG:
        table = f"scrydex_{tcg.package}_cards"
        held  = await columns(conn, table)
        if not held:
            # No table yet: the schema load creates it with the columns.
            continue

        for column in INCLUDES_COLUMNS:
            if column in held:
                continue
            LOG.debug("adding %s.%s", table, column)
            await conn.execute(
                f"ALTER TABLE {table} "
                f"ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0",
            )


MIGRATION = Migration(4, "add the cards includes columns", apply)
