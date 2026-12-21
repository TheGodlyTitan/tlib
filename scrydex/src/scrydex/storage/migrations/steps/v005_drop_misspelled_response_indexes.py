"""Drop the two response indexes whose names were missing an ``r``.

``CREATE INDEX IF NOT EXISTS`` under the corrected name leaves the
misspelled one in place beside it, so an existing database would carry
and maintain four indexes where it wants two. An index holds nothing of
its own, and the schema load rebuilds it in the same open.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from ..migration import Migration

if TYPE_CHECKING:
    import aiosqlite


__all__ = (
    "MIGRATION",
)


MISSPELLED_INDEXES = (
    "scydex_responses_fetched_at_idx",
    "scydex_responses_path_idx",
)
"""The index names as they were written before the ``r`` was put back."""


async def apply(conn: aiosqlite.Connection) -> None:
    """Drop the misspelled indexes if they exist.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to migrate.
    """
    for name in MISSPELLED_INDEXES:
        await conn.execute(f"DROP INDEX IF EXISTS {name}")


MIGRATION = Migration(5, "drop the misspelled response indexes", apply)
