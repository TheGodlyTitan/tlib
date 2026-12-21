"""Migration checks on SQLite files built without loading the schema."""
from __future__ import annotations
import asyncio
import pkgutil
import re

import aiosqlite
import pytest

from scrydex.errors import (
    StorageMigrationError,
    StorageError,
)
from scrydex.storage.migrations import (
    SCHEMA_VERSION,
    read_version,
    MIGRATIONS,
    Migration,
    columns,
    upgrade,
    steps,
)


STEP_MODULE = re.compile(r"v(\d{3})_\w+")
"""Step module names with the version in the first capture group."""


async def _tables(conn: aiosqlite.Connection) -> set[str]:
    async with conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'",
    ) as cursor:
        return {row[0] for row in await cursor.fetchall()}


def test_every_step_module_is_registered_under_its_number():
    """Check that every numbered module supplies its registered step."""
    found = {
        int(match[1]): info.name
        for info in pkgutil.iter_modules(steps.__path__)
        if (match := STEP_MODULE.fullmatch(info.name))
    }

    assert sorted(found) == [step.version for step in MIGRATIONS]
    for step in MIGRATIONS:
        assert step.apply.__module__.endswith(found[step.version])


def test_the_version_is_the_last_step():
    """Check that the last step sets the schema version."""
    assert SCHEMA_VERSION == MIGRATIONS[-1].version


def test_a_new_file_is_stamped_without_creating_anything(tmp_path):
    """Check that repeated upgrades stamp an empty file without tables."""
    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "new.db") as conn:
            assert await upgrade(conn) == 0
            assert await read_version(conn) == SCHEMA_VERSION
            assert await _tables(conn) == set()
            assert await upgrade(conn) == SCHEMA_VERSION

    asyncio.run(check())


def test_the_includes_columns_are_added_and_existing_rows_read_zero(tmp_path):
    """Check that existing cards get zero for the raw price flag."""
    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "old.db") as conn:
            await conn.execute(
                "CREATE TABLE scrydex_pokemon_cards (id TEXT, data TEXT)",
            )
            await conn.execute(
                "INSERT INTO scrydex_pokemon_cards VALUES ('a', '{}')",
            )
            await conn.commit()

            await upgrade(conn)

            assert {
                "includes_pop_report",
                "includes_raw_prices",
                "includes_graded_prices",
            } <= await columns(conn, "scrydex_pokemon_cards")

            async with conn.execute(
                "SELECT includes_raw_prices FROM scrydex_pokemon_cards",
            ) as cursor:
                assert await cursor.fetchall() == [(0,)]

    asyncio.run(check())


def test_the_metadata_mirror_column_is_added_to_a_pre_ledger_table(tmp_path):
    """Check that existing metadata gains the schema version column."""
    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "pre_ledger.db") as conn:
            await conn.execute(
                "CREATE TABLE scrydex_metadata ("
                "    id INTEGER PRIMARY KEY, sdk_version TEXT,"
                "    api_version TEXT, created_at TEXT, updated_at TEXT"
                ")",
            )
            await conn.commit()

            await upgrade(conn)

            assert "schema_version" in await columns(
                conn, "scrydex_metadata",
            )

    asyncio.run(check())


def test_the_coverage_domain_column_is_renamed_and_its_rows_survive(
    tmp_path,
):
    """Check that renaming the game column preserves coverage records."""
    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "v006.db") as conn:
            await conn.execute(
                "CREATE TABLE scrydex_coverage ("
                "    domain TEXT NOT NULL, resource TEXT NOT NULL,"
                "    expansion_id TEXT NOT NULL,"
                "    record_count INTEGER NOT NULL,"
                "    synced_at TEXT NOT NULL,"
                "    has_raw_prices INTEGER NOT NULL DEFAULT 0,"
                "    has_graded_prices INTEGER NOT NULL DEFAULT 0,"
                "    has_pop_reports INTEGER NOT NULL DEFAULT 0,"
                "    PRIMARY KEY (domain, resource, expansion_id)"
                ")",
            )
            await conn.execute(
                "INSERT INTO scrydex_coverage "
                "(domain, resource, expansion_id, record_count, synced_at) "
                "VALUES ('pokemon', 'cards', 'sv1', 258, '2025-01-01')",
            )
            await conn.commit()

            await upgrade(conn)

            held = await columns(conn, "scrydex_coverage")
            assert "tcg" in held
            assert "domain" not in held

            async with conn.execute(
                "SELECT tcg, resource, expansion_id, record_count "
                "FROM scrydex_coverage",
            ) as cursor:
                assert await cursor.fetchall() == [
                    ("pokemon", "cards", "sv1", 258),
                ]

    asyncio.run(check())


def test_a_pre_json_file_is_refused_and_left_at_nothing(tmp_path):
    """Check the cause and unchanged version when cards lack JSON data."""
    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "ancient.db") as conn:
            await conn.execute(
                "CREATE TABLE scrydex_pokemon_cards (id TEXT, name TEXT)",
            )
            await conn.commit()

            with pytest.raises(
                StorageMigrationError, match="predates the JSON",
            ) as caught:
                await upgrade(conn)

            assert caught.value.step is MIGRATIONS[0]
            assert caught.value.at == 0
            assert caught.value.target == SCHEMA_VERSION
            cause = caught.value.__cause__
            assert isinstance(cause, StorageError)
            assert await read_version(conn) == 0
            assert not conn.in_transaction

    asyncio.run(check())


def test_a_file_from_a_newer_release_is_refused_before_any_step(tmp_path):
    """Check that a newer schema is refused before any step runs."""
    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "future.db") as conn:
            await conn.execute(
                f"PRAGMA user_version = {SCHEMA_VERSION + 1:d}",
            )

            with pytest.raises(
                StorageMigrationError, match="newer release",
            ) as caught:
                await upgrade(conn)

            assert caught.value.step is None
            assert caught.value.at == SCHEMA_VERSION + 1
            assert caught.value.target == SCHEMA_VERSION

    asyncio.run(check())


def test_a_step_that_fails_halfway_rolls_back_its_ddl_and_its_stamp(
    tmp_path, monkeypatch,
):
    """Check that a failed step leaves no new table or version stamp."""
    async def half_then_fail(conn: aiosqlite.Connection) -> None:
        """Create a table and fail before the step can commit."""
        await conn.execute("CREATE TABLE half_done (x)")
        raise RuntimeError("boom")

    bad = Migration(1, "fails halfway", half_then_fail)
    monkeypatch.setattr(
        "scrydex.storage.migrations.runner.pending", lambda at: (bad,),
    )

    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "failed.db") as conn:
            with pytest.raises(
                StorageMigrationError, match="fails halfway",
            ) as caught:
                await upgrade(conn)

            assert caught.value.step is bad
            cause = caught.value.__cause__
            assert isinstance(cause, RuntimeError)
            assert "half_done" not in await _tables(conn)
            assert await read_version(conn) == 0
            assert not conn.in_transaction

    asyncio.run(check())


def test_the_steps_before_a_failing_one_stay_committed(tmp_path, monkeypatch):
    """Check that a later failure preserves completed steps."""
    async def fine(conn: aiosqlite.Connection) -> None:
        """Create a table to mark a completed step."""
        await conn.execute("CREATE TABLE done (x)")

    async def fails(conn: aiosqlite.Connection) -> None:
        """Fail before the runner can record the step."""
        raise RuntimeError("boom")

    monkeypatch.setattr(
        "scrydex.storage.migrations.runner.pending",
        lambda at: (
            Migration(1, "succeeds", fine),
            Migration(2, "fails", fails),
        ),
    )

    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "partial.db") as conn:
            with pytest.raises(StorageMigrationError) as caught:
                await upgrade(conn)

            assert caught.value.at == 1
            assert "done" in await _tables(conn)
            assert await read_version(conn) == 1

    asyncio.run(check())


def test_upgrade_refuses_a_connection_already_in_a_transaction(tmp_path):
    """Check that upgrades reject an open transaction."""
    async def check() -> None:
        async with aiosqlite.connect(tmp_path / "busy.db") as conn:
            await conn.execute("CREATE TABLE t (x)")
            await conn.execute("INSERT INTO t VALUES (1)")
            assert conn.in_transaction

            with pytest.raises(RuntimeError, match="transaction"):
                await upgrade(conn)

    asyncio.run(check())


def test_a_migration_failure_is_still_a_storage_error():
    """Check that storage error handlers catch migration failures."""
    assert issubclass(StorageMigrationError, StorageError)
