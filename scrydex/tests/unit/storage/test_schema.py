"""Pin the table names, index names and SQL emitted for a fresh database.

The per-game DDL fixtures record the expected schema independently of
the shared template. Schema changes must preserve compatibility with
existing cache files or provide a migration.
"""
from __future__ import annotations
import asyncio
import re

import aiosqlite
import pytest

from scrydex.storage.migrations import (
    SCHEMA_VERSION,
    MIGRATIONS,
    pending,
)
from scrydex.storage import (
    ExpansionRepository,
    ProductRepository,
    CardRepository,
    ScrydexStorage,
)
from scrydex.errors import StorageError
from scrydex.lib import TCG


PREFIXES = {
    TCG.POKEMON:   "scrydex_pokemon",
    TCG.LORCANA:   "scrydex_lorcana",
    TCG.RIFTBOUND: "scrydex_riftbound",
    TCG.GUNDAM:    "scrydex_gundam",
    TCG.ONE_PIECE: "scrydex_one_piece",
    TCG.MTG:       "scrydex_mtg",
}
"""What each game's tables are named with.

Written out rather than composed, because composing them here would be
the same expression production composes and would agree with itself
whatever `TCG.package` came to mean. A prefix is interpolated into every
statement a repository runs, so a changed one reads and writes another
game's tables -- or none.
"""

# Every table a fresh database holds. Three belong to no game, four to
# every game -- cards, expansions and the two dynamic halves of a card
# -- and the last three to the games whose API serves more than cards
# and expansions.
#
# Four were dropped by
# docs/proposals/v4/complete/003-bound-the-database-and-give-it-an-api.md:
# `scrydex_domain_metadata` and the two price-history tables, which were
# declared, indexed and read by no Python code, and the index over them.
SHARED_TABLES = {
    "scrydex_metadata",
    "scrydex_responses",
    "scrydex_coverage",
}

OWN_TABLES = {
    "scrydex_pokemon_products",
    "scrydex_pokemon_listings",
    "scrydex_one_piece_products",
}

# The cards table, as every game gets it. Written out rather than
# derived: a test that renders the template it is checking checks
# nothing.
CARDS_TABLE = """CREATE TABLE {prefix}_cards (
    id                     TEXT    PRIMARY KEY,
    expansion_id           TEXT    NOT NULL,
    expansion_sort_order   INTEGER NOT NULL,
    data                   TEXT    NOT NULL CHECK (json_valid(data)),
    includes_pop_report    INTEGER NOT NULL,
    includes_raw_prices    INTEGER NOT NULL,
    includes_graded_prices INTEGER NOT NULL,
    fetched_at             TEXT    NOT NULL
) STRICT"""

EXPANSIONS_TABLE = """CREATE TABLE {prefix}_expansions (
    id         TEXT PRIMARY KEY,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL
) STRICT"""

CARDS_INDEX = """CREATE INDEX {prefix}_cards_expansion_idx
    ON {prefix}_cards (expansion_id, expansion_sort_order)"""

# The two halves of a card that move. Keyed by the variant, because that
# is how both arrive, and `data` like every other entity table so
# `StorageManager` finds them.
POP_REPORTS_TABLE = """CREATE TABLE {prefix}_pop_reports (
    card_id    TEXT NOT NULL,
    variant    TEXT NOT NULL,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (card_id, variant)
) STRICT, WITHOUT ROWID"""

PRICES_TABLE = """CREATE TABLE {prefix}_prices (
    card_id    TEXT NOT NULL,
    variant    TEXT NOT NULL,
    kind       TEXT NOT NULL,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (card_id, variant, kind)
) STRICT, WITHOUT ROWID"""


@pytest.fixture
def emitted(tmp_path):
    """`sqlite_master`, keyed by name, for a database just built."""
    storage = ScrydexStorage(tmp_path / "schema.db")

    async def read() -> dict[str, tuple[str, str | None]]:
        conn = await storage.connection()
        async with conn.execute(
            "SELECT type, name, sql FROM sqlite_master",
        ) as cursor:
            rows = await cursor.fetchall()
        await storage.close()
        return {
            row["name"]: (row["type"], row["sql"]) for row in rows
        }

    return asyncio.run(read())


def names(emitted, kind: str) -> set[str]:
    """Every object of one `sqlite_master` type, minus SQLite's own."""
    return {
        name
        for name, (type_, _) in emitted.items()
        if type_ == kind and not name.startswith("sqlite_")
    }


# ── Schema Objects ───────────────────────────────────────────────────────────

def test_every_tcg_gets_its_four_entity_tables(emitted):
    """Require exactly the shared, game-specific and per-game tables."""
    expected = SHARED_TABLES | OWN_TABLES | {
        f"scrydex_{tcg.package}_{entity}"
        for tcg in TCG
        for entity in ("cards", "expansions", "pop_reports", "prices")
    }
    assert names(emitted, "table") == expected


def test_every_tcg_gets_its_cards_index(emitted):
    """Require exactly the card, product and response indexes."""
    expected = {
        f"scrydex_{tcg.package}_cards_expansion_idx"
        for tcg in TCG
    } | {
        "scrydex_pokemon_products_expansion_idx",
        "scrydex_one_piece_products_expansion_idx",
        "scrydex_responses_fetched_at_idx",
        "scrydex_responses_path_idx",
    }
    assert names(emitted, "index") == expected


# ── Emitted SQL ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("tcg", list(TCG), ids=lambda d: d.package)
@pytest.mark.parametrize(
    "literal",
    [
        CARDS_TABLE,
        EXPANSIONS_TABLE,
        POP_REPORTS_TABLE,
        PRICES_TABLE,
        CARDS_INDEX,
    ],
    ids=["cards", "expansions", "pop_reports", "prices", "cards_index"],
)
def test_the_emitted_ddl_is_the_same_for_every_tcg(
    emitted, tcg, literal,
):
    """Match the emitted DDL to the literal after prefix substitution."""
    prefix   = f"scrydex_{tcg.package}"
    expected = literal.replace("{prefix}", prefix)
    name     = re.search(r"CREATE (?:TABLE|INDEX) (\S+)", expected).group(1)
    assert emitted[name][1] == expected


def test_no_unrendered_placeholder_reaches_the_database(emitted):
    """Check that every schema object name has a rendered prefix."""
    # `entities.sql` is a template, and a substitution that silently did
    # not happen would leave a table literally called `{prefix}_cards`.
    assert [name for name in emitted if "{" in name] == []


# ── Table Prefixes ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("tcg", TCG, ids=lambda t: t.package)
def test_a_games_prefix_names_tables_that_exist(emitted, tcg):
    """Verify that each repository prefix resolves to its entity tables."""
    for entity in ("cards", "expansions", "pop_reports", "prices"):
        assert f"{PREFIXES[tcg]}_{entity}" in emitted


def test_the_six_prefixes_are_the_six_tcgs():
    """Check that the literal prefixes match those composed from every game."""
    assert PREFIXES == {tcg: f"scrydex_{tcg.package}" for tcg in TCG}


def test_a_table_prefix_is_composed_from_a_tcg_and_not_a_caller_string():
    """Restrict interpolated table prefixes to game-derived names."""
    # The prefix reaches SQL by f-string, because SQLite takes no
    # parameter in place of a table name. That is only safe while it
    # cannot come from a caller: every repository is handed one composed
    # from `TCG.package`, and declares none of its own.
    for repository in (
        CardRepository, ExpansionRepository, ProductRepository,
    ):
        assert not hasattr(repository, "table_prefix")
    for prefix in PREFIXES.values():
        assert re.fullmatch(r"scrydex_[a-z_]+", prefix)


# ── Migrations ───────────────────────────────────────────────────────────────

def test_the_per_listing_table_is_replaced_by_the_snapshot_table(tmp_path):
    """Replace the legacy listing columns with the snapshot columns.

    `CREATE TABLE IF NOT EXISTS` preserves the legacy key. The
    migration drops the rows because the old key did not identify
    which listings formed a snapshot together.
    """
    path = tmp_path / "old.db"

    async def write_the_old_shape() -> None:
        # Not the whole old schema -- only the one table, which is all
        # the migration looks at.
        conn = await aiosqlite.connect(path)
        await conn.execute(
            "CREATE TABLE scrydex_pokemon_listings ("
            "    id TEXT PRIMARY KEY,"
            "    data TEXT NOT NULL,"
            "    fetched_at TEXT NOT NULL"
            ") STRICT",
        )
        await conn.execute(
            "INSERT INTO scrydex_pokemon_listings VALUES (?, ?, ?)",
            ("6d690f4c-e467-432a-9735-2ecc493ba012", "{}", "2026-01-01"),
        )
        await conn.commit()
        await conn.close()

    async def reopen_and_read() -> set[str]:
        storage = ScrydexStorage(path)
        conn    = await storage.connection()
        async with conn.execute(
            "PRAGMA table_info(scrydex_pokemon_listings)",
        ) as cursor:
            columns = {row["name"] for row in await cursor.fetchall()}
        await storage.close()
        return columns

    asyncio.run(write_the_old_shape())
    # Opening it is the migration, and it does not raise.
    assert asyncio.run(reopen_and_read()) == {
        "card_id", "sort", "params", "data", "updated_at",
    }


def test_the_snapshot_table_survives_a_second_open(db_path):
    """Keep stored snapshots when a migrated database reopens."""
    # The migration keys off the `id` column, so it must not fire on a
    # table it already replaced -- which would drop every snapshot on
    # every connect.
    path = db_path

    async def write_a_snapshot() -> None:
        storage = ScrydexStorage(path)
        async with storage.transaction():
            await storage.execute(
                "INSERT INTO scrydex_pokemon_listings "
                "(card_id, sort, params, data, updated_at) "
                "VALUES ('base1-4', 'newest', '{}', '[]', '2026-01-01')",
            )
        await storage.close()

    async def count_snapshots() -> int:
        storage = ScrydexStorage(path)
        held = await storage.count(
            "SELECT count(*) FROM scrydex_pokemon_listings",
        )
        await storage.close()
        return held

    asyncio.run(write_a_snapshot())
    assert asyncio.run(count_snapshots()) == 1


# ── Schema Version Ledger ────────────────────────────────────────────────────

def test_a_fresh_database_lands_at_the_current_schema_version(tmp_path):
    """Stamp a fresh database with the current schema version."""
    # The stamp is what makes every historical step run once rather than
    # on every open, so a file that is never stamped is a file that is
    # repaired forever.
    assert asyncio.run(_version(tmp_path / "fresh.db")) == SCHEMA_VERSION


def test_a_reopen_changes_nothing(db_path):
    """Keep the current schema stamp across successive opens."""
    path = db_path
    assert asyncio.run(_version(path)) == SCHEMA_VERSION
    assert asyncio.run(_version(path)) == SCHEMA_VERSION


def test_the_ledger_is_the_list_and_the_list_is_in_order():
    """Match the schema version to a contiguous, ordered migration ledger."""
    # `registry.py` raises at import time on a gap or a repeat, so this
    # is the list agreeing with the version the schema is stamped at.
    assert SCHEMA_VERSION == MIGRATIONS[-1].version
    assert [step.version for step in MIGRATIONS] == list(
        range(1, len(MIGRATIONS) + 1),
    )


def test_a_current_file_has_nothing_pending_and_a_bare_one_has_everything():
    """
    Return no migrations for a current file and every step for version
    zero.
    """
    assert pending(SCHEMA_VERSION) == ()
    assert pending(0) == MIGRATIONS


def test_a_file_from_a_newer_release_is_refused(tmp_path):
    """Raise a storage error when the database version exceeds the ledger."""
    path = tmp_path / "newer.db"
    asyncio.run(_version(path))
    asyncio.run(stamp(path, SCHEMA_VERSION + 1))

    with pytest.raises(StorageError, match="newer release"):
        asyncio.run(_version(path))


def test_a_database_written_before_the_ledger_is_stamped_in_place(tmp_path):
    """Stamp a pre-ledger database while preserving its SDK metadata row.

    The existing metadata table lacks `schema_version`. Loading
    the schema preserves that table and the migration adds the
    column needed by older releases.
    """
    path = tmp_path / "pre_ledger.db"
    asyncio.run(_version(path))
    asyncio.run(drop_the_version_column(path))
    # Such a file predates the pragma too, so it is at 0.
    asyncio.run(stamp(path, 0))

    assert "schema_version" not in asyncio.run(
        _columns(path, "scrydex_metadata"),
    )
    assert asyncio.run(_version(path)) == SCHEMA_VERSION
    assert asyncio.run(_sdk_versions(path)) == 1


def test_a_metadata_table_with_no_row_reads_as_unmigrated(tmp_path):
    """
    Restore the metadata stamp on reopening a database with an empty
    row set.


    `executescript` commits the schema before metadata is written.
    A first open interrupted between those steps leaves this state.
    """
    path = tmp_path / "half.db"
    asyncio.run(_version(path))
    asyncio.run(forget_the_metadata_row(path))

    assert asyncio.run(_version(path)) == SCHEMA_VERSION


def test_a_stamped_file_runs_no_repair(db_path):
    """Keep legacy coverage in a current file and rebuild it when unstamped."""
    path = db_path
    asyncio.run(_version(path))
    asyncio.run(old_coverage_table(path))

    # Stamped: the repair is behind this file, so it stays as it is.
    asyncio.run(_version(path))
    assert "scope" in asyncio.run(_columns(path, "scrydex_coverage"))

    # Unstamped: the repair is ahead of it, so it fires.
    asyncio.run(stamp(path, 0))
    asyncio.run(_version(path))
    assert "scope" not in asyncio.run(_columns(path, "scrydex_coverage"))


def test_the_misspelled_response_indexes_are_dropped(db_path):
    """Replace misspelled response indexes when upgrading a version-four file.

    Creating the corrected indexes leaves the misspelled ones in
    place unless the migration drops them.
    """
    path = db_path
    asyncio.run(_version(path))
    asyncio.run(misspelled_indexes(path))
    asyncio.run(stamp(path, 4))

    asyncio.run(_version(path))
    assert asyncio.run(_response_indexes(path)) == {
        "scrydex_responses_path_idx",
        "scrydex_responses_fetched_at_idx",
    }


def test_a_pre_json_database_is_still_refused(tmp_path):
    """Raise a storage error for the pre-JSON card schema.

    A legacy file reports version zero and reaches the refusal step.
    """
    path = tmp_path / "pre_json.db"

    async def write_the_old_shape() -> None:
        conn = await aiosqlite.connect(path)
        await conn.execute(
            "CREATE TABLE scrydex_pokemon_cards ("
            "    id TEXT PRIMARY KEY, name TEXT NOT NULL"
            ") STRICT",
        )
        await conn.commit()
        await conn.close()

    asyncio.run(write_the_old_shape())
    with pytest.raises(StorageError, match="predates the JSON entity"):
        asyncio.run(_version(path))


# ── Ledger Test Helpers ──────────────────────────────────────────────────────

async def _version(path) -> int:
    """Open the database -- which migrates it -- and read its stamp.

    The mirrored one, so that this reads what an older release would.
    """
    storage = ScrydexStorage(path)
    try:
        return await storage.count(
            "SELECT schema_version FROM scrydex_metadata WHERE id = 1",
        )
    finally:
        await storage.close()


async def stamp(path, version: int) -> None:
    """Put the file back at `version`, the ledger being the pragma.

    The metadata row is only mirrored into, so writing that instead
    would leave the real ledger where it was and run no step.
    """
    conn = await aiosqlite.connect(path)
    await conn.execute(f"PRAGMA user_version = {version:d}")
    await conn.commit()
    await conn.close()


async def _columns(path, table: str) -> set[str]:
    conn             = await aiosqlite.connect(path)
    conn.row_factory = aiosqlite.Row
    async with conn.execute(f"PRAGMA table_info({table})") as cursor:
        held = {row["name"] for row in await cursor.fetchall()}
    await conn.close()
    return held


async def forget_the_metadata_row(path) -> None:
    """Delete the metadata row while keeping the schema and ledger."""
    conn = await aiosqlite.connect(path)
    await conn.execute("DELETE FROM scrydex_metadata")
    await conn.commit()
    await conn.close()


async def drop_the_version_column(path) -> None:
    """The metadata table as it was before there was a ledger."""
    conn = await aiosqlite.connect(path)
    await conn.execute(
        "ALTER TABLE scrydex_metadata DROP COLUMN schema_version",
    )
    await conn.commit()
    await conn.close()


async def _sdk_versions(path) -> int:
    conn = await aiosqlite.connect(path)
    async with conn.execute(
        "SELECT count(*) FROM scrydex_metadata WHERE sdk_version IS NOT NULL",
    ) as cursor:
        row = await cursor.fetchone()
    await conn.close()
    assert row is not None
    return int(row[0])


async def old_coverage_table(path) -> None:
    """The coverage table as it was keyed before expansions: by scope."""
    conn = await aiosqlite.connect(path)
    await conn.execute("DROP TABLE scrydex_coverage")
    await conn.execute(
        "CREATE TABLE scrydex_coverage ("
        "    scope TEXT PRIMARY KEY, record_count INTEGER NOT NULL"
        ") STRICT",
    )
    await conn.commit()
    await conn.close()


async def misspelled_indexes(path) -> None:
    """Create the legacy response indexes with their original names."""
    conn = await aiosqlite.connect(path)
    await conn.execute(
        "CREATE INDEX scydex_responses_path_idx "
        "ON scrydex_responses (path)",
    )
    await conn.execute(
        "CREATE INDEX scydex_responses_fetched_at_idx "
        "ON scrydex_responses (fetched_at)",
    )
    await conn.commit()
    await conn.close()


async def _response_indexes(path) -> set[str]:
    conn             = await aiosqlite.connect(path)
    conn.row_factory = aiosqlite.Row
    async with conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' "
        "AND tbl_name = 'scrydex_responses' AND name NOT LIKE 'sqlite_%'",
    ) as cursor:
        held = {row["name"] for row in await cursor.fetchall()}
    await conn.close()
    return held
