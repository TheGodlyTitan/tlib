"""Drop a listings table keyed by listing ID, so the one keyed by card
and sort order replaces it.

The old one-row-per-listing key would otherwise survive the schema load
and fail on the first insert. Nothing reads the old rows either way: a
snapshot is not reconstructible from loose listings, because which
hundred were the newest together is what that table did not record.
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
    """Drop ``scrydex_pokemon_listings`` if it is still keyed by ``id``.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to migrate.
    """
    if "id" in await columns(conn, "scrydex_pokemon_listings"):
        LOG.info(
            "replacing the per-listing table with the snapshot "
            "table; discover_listings is what fills it again",
        )
        await conn.execute("DROP TABLE scrydex_pokemon_listings")


MIGRATION = Migration(3, "drop the per-listing listings table", apply)
