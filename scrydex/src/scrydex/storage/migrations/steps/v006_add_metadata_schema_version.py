"""Give an existing metadata table the column older releases read.

``PRAGMA user_version`` is the ledger now, but the row in
``scrydex_metadata`` is still mirrored into, so that an older SDK
opening a newer file still notices. ``CREATE TABLE IF NOT EXISTS``
leaves a metadata table written before that column existed alone, and
the mirror after the schema load would then fail on a column that is
not there.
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
    """Add ``scrydex_metadata.schema_version`` if the table lacks it.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to migrate.
    """
    held = await columns(conn, "scrydex_metadata")
    if held and "schema_version" not in held:
        LOG.debug("adding scrydex_metadata.schema_version")
        await conn.execute(
            "ALTER TABLE scrydex_metadata "
            "ADD COLUMN schema_version INTEGER NOT NULL DEFAULT 0",
        )


MIGRATION = Migration(6, "add the metadata schema_version column", apply)
