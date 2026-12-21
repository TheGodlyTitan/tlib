"""Drop a coverage table keyed by request path, so the one keyed by
game, resource and expansion replaces it.

The old single-column key would otherwise survive the schema load and
fail on the first insert. Dropped rather than refused, a coverage row
being bookkeeping about the data and not the data: the bodies it was
derived from are still stored, so the next sweep of a scope replays them
for no credit and writes the row again.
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
    """Drop ``scrydex_coverage`` if it still has the old ``scope`` key.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to migrate.
    """
    if "scope" in await columns(conn, "scrydex_coverage"):
        LOG.info(
            "replacing the request-path coverage table; the next "
            "sweep of each scope rewrites its row for no credit",
        )
        await conn.execute("DROP TABLE scrydex_coverage")


MIGRATION = Migration(2, "drop the request-path coverage table", apply)
