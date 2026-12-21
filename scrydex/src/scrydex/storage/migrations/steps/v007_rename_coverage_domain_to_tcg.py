"""Rename the coverage table's game column from ``domain`` to ``tcg``.

The column holds a game's path segment, and the SDK calls that a `TCG`
now. ``CREATE TABLE IF NOT EXISTS`` leaves a coverage table written
under the old name alone, so every query the schema load goes on to run
would fail on a column that is not there.

Safe in both directions because `ScrydexStorage._init_schema` upgrades
before it loads the schema: on a new file there is no table yet and this
does nothing, and on an older one the rename lands before
``coverage.sql`` becomes a no-op.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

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


async def apply(conn: aiosqlite.Connection) -> None:
    """Rename ``scrydex_coverage.domain`` to ``tcg`` if it is still
    there.

    ``RENAME COLUMN`` carries the primary key over with it, so the key
    needs no step of its own.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to migrate.
    """
    if "domain" in await columns(conn, "scrydex_coverage"):
        LOG.debug("renaming scrydex_coverage.domain to tcg")
        await conn.execute(
            "ALTER TABLE scrydex_coverage RENAME COLUMN domain TO tcg",
        )


MIGRATION = Migration(7, "rename the coverage domain column to tcg", apply)
