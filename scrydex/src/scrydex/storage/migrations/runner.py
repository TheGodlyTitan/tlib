"""Reading a file's schema version and bringing it up to date."""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from scrydex.errors import StorageMigrationError

from .registry import (
    SCHEMA_VERSION,
    MIGRATIONS,
)

if TYPE_CHECKING:
    import aiosqlite
    from .migration import Migration


__all__ = (
    "read_version",
    "pending",
    "upgrade",
)


LOG = logging.getLogger(__name__)


async def read_version(conn: aiosqlite.Connection) -> int:
    """Return the generation a file is stamped at.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to inspect.

    Returns
    -------
    `int`
        The file's ``PRAGMA user_version``. `0` for a new file, and for
        one written before the SDK stamped it there.
    """
    async with conn.execute("PRAGMA user_version") as cursor:
        row = await cursor.fetchone()
    assert row is not None
    return row[0]


def pending(at: int) -> tuple[Migration, ...]:
    """Return the steps a file at generation `at` has not run, in order.

    Parameters
    ----------
    at : `int`
        The generation the file is stamped at. `0` runs every step.

    Returns
    -------
    `tuple` [`Migration`, ...]
        The steps past `at`, oldest first. Empty for a file already at
        `SCHEMA_VERSION`.

    Raises
    ------
    `StorageMigrationError`
        If the file is stamped past `SCHEMA_VERSION`, meaning a newer
        release of the SDK wrote it. Its `step` is `None`. Nothing is
        read and nothing is changed.
    """
    if at > SCHEMA_VERSION:
        raise StorageMigrationError(
            f"this database was written by a newer release of the SDK: "
            f"its schema is at generation {at} and this release knows "
            f"{SCHEMA_VERSION}. Upgrade scrydex, or point "
            f"storage.db_path at a different file. Nothing was read and "
            f"nothing was changed.",
            at=at,
            target=SCHEMA_VERSION,
        )
    return tuple(step for step in MIGRATIONS if step.version > at)


async def upgrade(conn: aiosqlite.Connection) -> int:
    """Run every step the file has not, each in its own transaction.

    Call this on open, before the schema load. Each step and the stamp
    that records it commit together, so a crash or a raising step
    leaves the file at the last step that finished, never between two.
    A second process opening the same file waits on the write lock and
    then skips the steps the first one already ran.

    Parameters
    ----------
    conn : `aiosqlite.Connection`
        The connection to migrate. Must not be inside a transaction.

    Returns
    -------
    `int`
        The generation the file was at before this call.

    Raises
    ------
    `StorageMigrationError`
        If the file was written by a newer release (see `pending`), or
        a step refuses the file or fails. A step's own exception is
        chained as ``__cause__``. That step's changes are rolled back,
        and the steps before it stay committed.
    `RuntimeError`
        If `conn` is already inside a transaction.
    """
    if conn.in_transaction:
        raise RuntimeError(
            "upgrade() opens a transaction per step, so it needs a "
            "connection with none open; commit or roll back first",
        )

    start = await read_version(conn)
    for step in pending(start):
        # IMMEDIATE takes the write lock now, so two processes can't
        # both decide a step is pending and both run it.
        await conn.execute("BEGIN IMMEDIATE")
        try:
            if await read_version(conn) >= step.version:
                await conn.rollback()
                continue
            LOG.info("migrating to schema %d: %s", step.version, step.name)
            await step.apply(conn)
            await conn.execute(f"PRAGMA user_version = {step.version:d}")
            await conn.commit()
        except Exception as exc:
            await conn.rollback()
            raise StorageMigrationError(
                f"schema step {step.version} ({step.name}) stopped the "
                f"upgrade: {exc}",
                at=step.version - 1,
                target=SCHEMA_VERSION,
                step=step,
            ) from exc
        except BaseException:
            # Cancellation and interrupts are rolled back but not
            # wrapped, so they still mean what they meant.
            await conn.rollback()
            raise
    return start