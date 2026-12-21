"""Tests for scrydex.storage.migrations.

Uses ``asyncio.run`` directly, so no pytest async plugin is needed.
"""
from __future__ import annotations

import asyncio
import pkgutil
import re

import aiosqlite
import pytest

from .error import StorageError, StorageMigrationError
from . import steps
from . import (
    MIGRATIONS,
    SCHEMA_VERSION,
    Migration,
    columns,
    read_version,
    upgrade,
)


def run(coro):
    return asyncio.run(coro)


async def connect(path) -> aiosqlite.Connection:
    return await aiosqlite.connect(path)


async def tables(conn) -> set[str]:
    async with conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    ) as cursor:
        return {row[0] for row in await cursor.fetchall()}


def test_every_step_module_is_registered_under_its_number():
    found = {
        int(match[1]): info.name
        for info in pkgutil.iter_modules(steps.__path__)
        if (match := re.fullmatch(r"v(\d{3})_\w+", info.name))
    }
    assert sorted(found) == [step.version for step in MIGRATIONS]
    for step in MIGRATIONS:
        assert step.apply.__module__.endswith(found[step.version])


def test_new_file_is_stamped_without_creating_anything(tmp_path):
    async def check():
        async with aiosqlite.connect(tmp_path / "new.db") as conn:
            assert await upgrade(conn) == 0
            assert await read_version(conn) == SCHEMA_VERSION
            assert await tables(conn) == set()
            assert await upgrade(conn) == SCHEMA_VERSION  # second open: no-op

    run(check())


def test_includes_columns_are_added_once(tmp_path):
    async def check():
        async with aiosqlite.connect(tmp_path / "old.db") as conn:
            await conn.execute(
                "CREATE TABLE scrydex_pokemon_cards (id TEXT, data TEXT)"
            )
            await conn.execute("INSERT INTO scrydex_pokemon_cards VALUES ('a', '{}')")
            await conn.commit()

            await upgrade(conn)
            held = await columns(conn, "scrydex_pokemon_cards")
            assert {"includes_pop_report", "includes_raw_prices",
                    "includes_graded_prices"} <= held
            async with conn.execute(
                "SELECT includes_raw_prices FROM scrydex_pokemon_cards"
            ) as cursor:
                assert await cursor.fetchall() == [(0,)]

    run(check())


def test_pre_json_file_is_refused_and_left_unchanged(tmp_path):
    async def check():
        async with aiosqlite.connect(tmp_path / "ancient.db") as conn:
            await conn.execute(
                "CREATE TABLE scrydex_pokemon_cards (id TEXT, name TEXT)"
            )
            await conn.commit()
            with pytest.raises(StorageMigrationError, match="predates the JSON") as caught:
                await upgrade(conn)
            assert caught.value.step is MIGRATIONS[0]
            assert (caught.value.at, caught.value.target) == (0, SCHEMA_VERSION)
            assert isinstance(caught.value.__cause__, StorageError)
            assert await read_version(conn) == 0
            assert not conn.in_transaction

    run(check())


def test_newer_file_is_refused(tmp_path):
    async def check():
        async with aiosqlite.connect(tmp_path / "future.db") as conn:
            await conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
            with pytest.raises(StorageMigrationError, match="newer release") as caught:
                await upgrade(conn)
            assert caught.value.step is None
            assert caught.value.at == SCHEMA_VERSION + 1

    run(check())


def test_failing_step_rolls_back_its_ddl_and_its_stamp(tmp_path, monkeypatch):
    async def half_then_fail(conn):
        await conn.execute("CREATE TABLE half_done (x)")
        raise RuntimeError("boom")

    bad = Migration(SCHEMA_VERSION + 1, "fails halfway", half_then_fail)
    monkeypatch.setattr(
        "scrydex.storage.migrations.runner.pending",
        lambda at: (bad,),
    )

    async def check():
        async with aiosqlite.connect(tmp_path / "f.db") as conn:
            with pytest.raises(StorageMigrationError, match="fails halfway") as caught:
                await upgrade(conn)
            assert caught.value.step is bad
            assert isinstance(caught.value.__cause__, RuntimeError)
            assert "half_done" not in await tables(conn)
            assert await read_version(conn) == 0

    run(check())


def test_migration_error_is_still_a_storage_error():
    assert issubclass(StorageMigrationError, StorageError)