from __future__ import annotations
from typing import TYPE_CHECKING
from importlib.resources import files
import sqlite3

from scrydex.errors import StorageMigrationError
from scrydex.lib import TCG

from .tables import PRODUCT_GAMES, table_prefix

if TYPE_CHECKING:
    import aiosqlite


__all__ = (
    "APPLICATION_ID",
    "SCHEMA_VERSION",
    "prepare_schema",
)


APPLICATION_ID = 0x53445832
"""Marks a file as this SDK's. The SDK before the rewrite set no mark."""

SCHEMA_VERSION = 100
"""The layout this release reads and writes.

The SDK before the rewrite counts to 7, and upgrades a file with any lower
number as if it were its own.
"""


def render_schema() -> str:
    """Return the statements that create whatever is missing."""
    folder = files(__package__) / "schema"
    shared, entities, products, pokemon = (
        (folder / f"{name}.sql").read_text(encoding="utf-8")
        for name in ("shared", "entities", "products", "pokemon")
    )
    parts = [shared, pokemon]
    for tcg in TCG:
        prefix = table_prefix(tcg)
        parts.append(entities.replace("{prefix}", prefix))
        if tcg in PRODUCT_GAMES:
            parts.append(products.replace("{prefix}", prefix))
    return "\n".join(parts)


async def prepare_schema(conn: aiosqlite.Connection) -> None:
    """Create the tables of a new file, and refuse a file of another kind.

    Creating is one transaction, so an interrupted open leaves an empty
    file. A table deleted from an existing file is created again.

    Raises
    ------
    `StorageMigrationError`
        If the file belongs to another program or an older SDK, or a newer
        release wrote it. Nothing in it is changed.
    """
    # One statement, so that another process creating the tables cannot come
    # between two of the answers.
    try:
        async with conn.execute(
            "SELECT user_version, application_id, "
            "(SELECT count(*) FROM sqlite_master) "
            "FROM pragma_user_version, pragma_application_id",
        ) as cursor:
            row = await cursor.fetchone()
    except sqlite3.DatabaseError as exc:
        if exc.sqlite_errorcode != sqlite3.SQLITE_NOTADB:
            raise
        raise StorageMigrationError(
            "this file is not a database. Point storage.db_path at a new "
            "file. Nothing was changed.",
            at     = 0,
            target = SCHEMA_VERSION,
        ) from exc
    assert row is not None
    at, owner, used = row

    if used and owner != APPLICATION_ID:
        raise StorageMigrationError(
            "this file was not created by this version of the SDK. Point "
            "storage.db_path at a new file. Nothing was changed.",
            at     = at,
            target = SCHEMA_VERSION,
        )
    if at > SCHEMA_VERSION:
        raise StorageMigrationError(
            f"this database was written by a newer release: its schema is "
            f"{at} and this release knows {SCHEMA_VERSION}. Upgrade the SDK, "
            "or point storage.db_path at a new file. Nothing was changed.",
            at     = at,
            target = SCHEMA_VERSION,
        )

    try:
        await conn.executescript(
            "BEGIN IMMEDIATE;\n"
            f"{render_schema()}\n"
            f"PRAGMA application_id = {APPLICATION_ID};\n"
            f"PRAGMA user_version = {SCHEMA_VERSION};\n"
            "COMMIT;",
        )
    except BaseException:
        await conn.rollback()
        raise
