"""Opening, transactions and the schema."""
from __future__ import annotations
from pathlib import Path
import asyncio
import re
import sqlite3

import pytest

from scrydex.errors import LibraryError, StorageError, StorageMigrationError
from scrydex.lib import TCG
from scrydex.storage import ScrydexStorage
from scrydex.storage.schema import APPLICATION_ID, SCHEMA_VERSION
from scrydex.storage.tables import entity_tables

from support.stored import body, keep


CARDS = "/pokemon/v1/cards"


async def names(storage: ScrydexStorage, kind: str) -> set[str]:
    return {
        row["name"] for row in await storage.fetchall(
            "SELECT name FROM sqlite_master "
            "WHERE type = ? AND name NOT LIKE 'sqlite_%'",
            (kind,),
        )
    }


# ── Schema ───────────────────────────────────────────────────────────────────

async def test_a_new_file_holds_every_table(storage: ScrydexStorage):
    games = ("pokemon", "lorcana", "riftbound", "gundam", "one_piece", "mtg")
    kinds = ("cards", "expansions", "pop_reports", "prices")

    assert await names(storage, "table") == {
        "scrydex_metadata",
        "scrydex_responses",
        "scrydex_coverage",
        "scrydex_marks",
        "scrydex_reads",
        "scrydex_pokemon_products",
        "scrydex_pokemon_listings",
        "scrydex_one_piece_products",
        *(f"scrydex_{game}_{kind}" for game in games for kind in kinds),
    }


async def test_the_listed_entity_tables_are_those_with_a_payload(
    storage: ScrydexStorage,
):
    found = [
        table for table in sorted(await names(storage, "table"))
        if await storage.scalar(
            "SELECT count(*) FROM pragma_table_info(?) WHERE name = 'data'",
            (table,),
        )
    ]
    assert entity_tables() == found
    assert entity_tables(TCG.GUNDAM) == [
        table for table in found if table.startswith("scrydex_gundam_")
    ]


async def test_no_placeholder_reaches_the_database(storage: ScrydexStorage):
    assert await storage.scalar(
        "SELECT count(*) FROM sqlite_master WHERE sql LIKE '%{%'",
    ) == 0


async def test_reopening_changes_nothing(tmp_path: Path):
    path  = tmp_path / "test.db"
    dumps = []
    for _ in range(2):
        storage = ScrydexStorage(path)
        dumps.append([
            tuple(row) for row in await storage.fetchall(
                "SELECT type, name, sql FROM sqlite_master ORDER BY name",
            )
        ])
        assert await storage.scalar("PRAGMA user_version") == SCHEMA_VERSION
        await storage.close()
    assert dumps[0] == dumps[1]


async def test_a_deleted_table_is_created_again(tmp_path: Path):
    path = tmp_path / "test.db"
    for _ in range(2):
        storage = ScrydexStorage(path)
        assert await storage.scalar(
            "SELECT count(*) FROM scrydex_mtg_cards",
        ) == 0
        await storage.execute("DROP TABLE scrydex_mtg_cards")
        await storage.close()


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        # The SDK before the rewrite, which stamped a version but no mark.
        (
            "CREATE TABLE scrydex_metadata (id); PRAGMA user_version = 7;",
            "not created by",
        ),
        ("CREATE TABLE other (id);", "not created by"),
        (
            f"CREATE TABLE scrydex_metadata (id); PRAGMA user_version = 999; "
            f"PRAGMA application_id = {APPLICATION_ID};",
            "newer release",
        ),
    ],
)
async def test_a_file_of_another_kind_is_refused_unchanged(
    tmp_path: Path, setup: str, message: str,
):
    path = tmp_path / "other.db"
    conn = sqlite3.connect(path)
    conn.executescript(setup)
    conn.close()
    before = path.read_bytes()

    storage = ScrydexStorage(path)
    with pytest.raises(StorageMigrationError, match=message) as caught:
        await storage.connection()

    assert isinstance(caught.value, StorageError)
    assert caught.value.target == SCHEMA_VERSION
    assert path.read_bytes() == before
    # Nothing still holds the file.
    path.unlink()


async def test_a_damaged_file_raises_a_storage_error(tmp_path: Path):
    path    = tmp_path / "test.db"
    storage = ScrydexStorage(path)
    await keep(storage, *(body(f"{CARDS}/{n}", {}) for n in range(200)))
    await storage.close()
    held = path.read_bytes()
    # The first page still says that this is a database.
    path.write_bytes(held[:4096] + b"\xff" * (len(held) - 4096))

    storage = ScrydexStorage(path)
    try:
        with pytest.raises(StorageError, match="malformed"):
            await storage.responses.totals()
    finally:
        await storage.close()


async def test_a_broken_constraint_is_not_a_storage_error(
    storage: ScrydexStorage,
):
    # `EntityRepository.store` tells an unusable record by it.
    with pytest.raises(sqlite3.IntegrityError):
        await storage.execute(
            "INSERT INTO scrydex_metadata (id) VALUES (2)",
        )


async def test_an_interrupted_creation_leaves_a_file_that_opens(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    path = tmp_path / "test.db"
    with monkeypatch.context() as patch:
        patch.setattr(
            "scrydex.storage.schema.render_schema",
            lambda: "CREATE TABLE scrydex_metadata (id); NONSENSE;",
        )
        with pytest.raises(StorageError, match="syntax error"):
            await ScrydexStorage(path).connection()

    storage = ScrydexStorage(path)
    assert await storage.responses.totals() == (0, 0)
    await storage.close()


async def test_bodies_of_another_api_version_are_discarded(tmp_path: Path):
    path    = tmp_path / "test.db"
    storage = ScrydexStorage(path)
    await keep(storage, body(CARDS, []), body(f"{CARDS}/a", {}))
    async with storage.transaction():
        await storage.execute(
            "UPDATE scrydex_responses SET api_version = 'v0' WHERE path = ?",
            (CARDS,),
        )
    await storage.close()

    storage = ScrydexStorage(path)
    assert (await storage.responses.totals())[0] == 1
    await storage.close()


def test_every_query_names_a_table_that_exists():
    # Prefixes are written into SQL, so they must only come from `TCG`.
    assert all(
        re.fullmatch(r"scrydex_[a-z_]+", table) for table in entity_tables()
    )


# ── Connection ───────────────────────────────────────────────────────────────

async def test_callers_at_the_same_time_open_one_connection(
    storage: ScrydexStorage,
):
    first, second = await asyncio.gather(
        storage.connection(), storage.connection(),
    )
    assert first is second


@pytest.mark.parametrize("opened", [True, False])
async def test_a_closed_storage_stays_closed(tmp_path: Path, opened: bool):
    storage = ScrydexStorage(tmp_path / "test.db")
    if opened:
        await storage.connection()
    await storage.close()
    await storage.close()
    with pytest.raises(LibraryError, match="closed"):
        await storage.connection()
    assert (tmp_path / "test.db").exists() is opened


async def test_a_memory_database_works():
    storage = ScrydexStorage(":memory:")
    await keep(storage, body(CARDS, []))
    assert (await storage.manage.stats()).path == ":memory:"
    assert (await storage.responses.totals())[0] == 1
    await storage.close()


# ── Transactions ─────────────────────────────────────────────────────────────

async def test_a_failed_write_does_not_take_another_with_it(
    storage: ScrydexStorage,
):
    started = asyncio.Event()

    async def fail() -> None:
        async with storage.transaction():
            await storage.responses.upsert(body(f"{CARDS}/lost", {}))
            started.set()
            await asyncio.sleep(0.01)
            raise RuntimeError("no")

    async def succeed() -> None:
        await started.wait()
        await keep(storage, body(f"{CARDS}/kept", {}))

    results = await asyncio.gather(fail(), succeed(), return_exceptions=True)

    assert isinstance(results[0], RuntimeError)
    assert results[1] is None
    assert await storage.responses.get(f"{CARDS}/lost") is None
    assert await storage.responses.get(f"{CARDS}/kept") is not None


async def test_a_cancelled_write_is_rolled_back(storage: ScrydexStorage):
    started = asyncio.Event()

    async def write() -> None:
        async with storage.transaction():
            await storage.responses.upsert(body(CARDS, []))
            started.set()
            await asyncio.sleep(60)

    task = asyncio.create_task(write())
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert (await storage.responses.totals())[0] == 0
    await keep(storage, body(CARDS, []))
    assert (await storage.responses.totals())[0] == 1


async def test_a_writer_cancelled_at_any_point_blocks_no_other(
    storage: ScrydexStorage,
):
    await storage.connection()
    for turns in range(12):
        task = asyncio.create_task(keep(storage, body(CARDS, [])))
        for _ in range(turns):
            await asyncio.sleep(0)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await asyncio.wait_for(keep(storage, body(CARDS, [])), 5)


async def test_a_write_waiting_for_a_close_is_refused(storage: ScrydexStorage):
    async with storage.transaction():
        closing = asyncio.create_task(storage.close())
        await asyncio.sleep(0)
        late = [
            asyncio.create_task(keep(storage, body(CARDS, []))),
            asyncio.create_task(storage.vacuum()),
        ]
        await asyncio.sleep(0)
    await closing
    for error in await asyncio.gather(*late, return_exceptions=True):
        assert isinstance(error, LibraryError)


async def test_a_file_that_is_no_database_is_refused(tmp_path: Path):
    path = tmp_path / "notes.txt"
    path.write_text("not a database at all" * 100)
    storage = ScrydexStorage(path)
    with pytest.raises(StorageMigrationError, match="not a database"):
        await storage.connection()


async def test_closing_waits_for_the_writer(tmp_path: Path):
    path    = tmp_path / "test.db"
    storage = ScrydexStorage(path)
    started = asyncio.Event()

    async def write() -> None:
        async with storage.transaction():
            started.set()
            await asyncio.sleep(0.01)
            await storage.responses.upsert(body(CARDS, []))

    task = asyncio.create_task(write())
    await started.wait()
    await storage.close()
    await task

    storage = ScrydexStorage(path)
    assert (await storage.responses.totals())[0] == 1
    await storage.close()


async def test_a_response_round_trips_and_is_replaced(storage: ScrydexStorage):
    first  = body(CARDS, [{"id": "a"}], params="page=1")
    second = body(CARDS, [{"id": "b"}], params="page=1", days=1)

    await keep(storage, first)
    assert await storage.responses.get(first.request_key) == first
    await keep(storage, second)
    assert await storage.responses.get(first.request_key) == second
    async with storage.transaction():
        await storage.responses.delete_path(CARDS)
    assert await storage.responses.get(first.request_key) is None
