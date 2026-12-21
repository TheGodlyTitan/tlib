from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
from pathlib import Path
from datetime import timedelta, datetime, UTC
import uuid
import json

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import (
    create_engine,
    inspect,
    text,
)
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database.models import (
    DrawHistory,
    Player,
    Base,
)
from database.schema import compare_schema
from lib.enums import (
    CardRarity,
    Setting,
)

from .helpers import (
    BARE_DELETE_ACTIONS,
    bare_action_metadata,
)
from .factories import (
    build_expansion,
    build_series,
    build_card,
    build_set,
)

if TYPE_CHECKING:
    from typing import (
        Sequence,
        Callable,
        Mapping,
    )
    from sqlalchemy.engine import Engine


# These tests drive the real Alembic environment against throwaway
# SQLite files, because the thing under test is precisely what the
# in-memory `engine` fixture cannot express: a database that already
# exists, at an older shape, being brought forward.
#
# They are synchronous on purpose. `icollect/database/migrations/env.py` calls
# `asyncio.run` for online migrations, which raises if a loop is already
# running — so an `async def` test here would fail on the event loop
# rather than on anything to do with the schema.


ROOT = Path(__file__).parents[2]

# The columns that arrived with SoftDeleteMixin and TimestampMixin after
# these tables had already been created, and so were missing from every
# database built before them. Dropping them from a fresh schema is how
# each test below reconstructs that "legacy" shape.
LEGACY_GAPS = (
    ("series",         "deleted_at"),
    ("expansions",     "deleted_at"),
    ("sets",           "deleted_at"),
    ("cards",          "deleted_at"),
    ("prints",         "deleted_at"),
    ("print_sequence", "created_at"),
    ("print_sequence", "updated_at"),
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _config(database: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    """
    The project's own Alembic config, pointed at a throwaway database.

    `env.py` reads the URL from `ICOLLECT_DATABASE_URL` and calls
    `load_dotenv()`, which does not overwrite a variable that is already
    set — so setting it here wins over the project's `.env`, and no test
    can reach the real database.
    """
    url = f"sqlite+aiosqlite:///{database.as_posix()}"
    monkeypatch.setenv("ICOLLECT_DATABASE_URL", url)

    # `env.py` hands alembic.ini to `fileConfig`, whose default is to
    # disable every logger it does not name. Alembic is exec'd fresh on
    # each run, so patching the real function here is enough to reach the
    # `from logging.config import fileConfig` inside it — without this,
    # migrating leaves the rest of the suite's `caplog` assertions with
    # nothing to capture.
    monkeypatch.setattr("logging.config.fileConfig", lambda *_, **__: None)

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "icollect" / "database" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    return config


def _engine(database: Path) -> Engine:
    """A synchronous engine on a throwaway database file."""
    return create_engine(f"sqlite:///{database.as_posix()}")


@pytest.fixture
def database(tmp_path: Path) -> Path:
    """Path to a throwaway SQLite file, not yet created."""
    return tmp_path / "test.db"


@pytest.fixture
def config(database: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    """Alembic config bound to the throwaway database."""
    return _config(database, monkeypatch)


# ── Prebuilt States ───────────────────────────────────────────────────────────

# Every state fixture below starts from `create_all`, which costs most
# of half a second against a SQLite file because each DDL statement is
# its own fsync. The state a given fixture builds is the same for every
# test that asks for it, so it is built once per session and copied per
# test, at a millisecond a copy.
#
# The copy is what keeps this honest: a test is handed a file of its
# own, under its own `tmp_path`, and may write to it as freely as it
# could before.

type StateBuilder = Callable[[Path], None]
"""Writes one prebuilt database state to the path it is given."""

type StateMaker = Callable[[str, StateBuilder, Path], Path]
"""Copies a named state, built once per session, to a path of its own."""


@pytest.fixture(scope="session")
def make_state(tmp_path_factory: pytest.TempPathFactory) -> StateMaker:
    """
    Copy a prebuilt database state into a path the caller owns.

    The state named is built by `build` the first time it is asked
    for and copied from then on, so a builder must be deterministic
    in everything the tests assert against.
    """
    root = tmp_path_factory.mktemp("states")

    def make(state: str, build: StateBuilder, into: Path) -> Path:
        template = root / f"{state}.db"
        if not template.exists():
            build(template)

        into.write_bytes(template.read_bytes())
        return into

    return make


def _build_legacy(database: Path) -> None:
    """Build the shape the mixin columns are missing from."""
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        for table, column in LEGACY_GAPS:
            conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))

    engine.dispose()


@pytest.fixture
def legacy(database: Path, make_state: StateMaker) -> Path:
    """
    A database at the pre-migration shape.

    Built from the current models and then cut back down: the columns in
    `LEGACY_GAPS` are dropped, leaving exactly what a database created
    before the mixins landed looks like.
    """
    return make_state("legacy", _build_legacy, database)


def _columns(database: Path, table: str) -> set[str]:
    """The live column names of `table`."""
    engine = _engine(database)
    try:
        return {column["name"] for column in inspect(engine).get_columns(table)}
    finally:
        engine.dispose()


def _drift(database: Path):
    """`compare_schema` against a database file."""
    engine = _engine(database)
    try:
        with engine.connect() as conn:
            return compare_schema(conn)
    finally:
        engine.dispose()


def _indexes(database: Path, table: str) -> set[str]:
    """The live index names on `table`."""
    engine = _engine(database)
    try:
        return {index["name"] for index in inspect(engine).get_indexes(table)}
    finally:
        engine.dispose()


def _delete_actions(database: Path) -> dict[tuple[str, str], str | None]:
    """
    The live `ON DELETE` action for each foreign key in
    `BARE_DELETE_ACTIONS`, keyed the same way.
    """
    engine = _engine(database)
    try:
        inspector = inspect(engine)
        live: dict[tuple[str, str], str | None] = {}
        for table, column in BARE_DELETE_ACTIONS:
            for key in inspector.get_foreign_keys(table):
                if column in key["constrained_columns"]:
                    live[table, column] = (key.get("options") or {}).get("ondelete")
        return live
    finally:
        engine.dispose()


def _build_bare(database: Path) -> None:
    """Build the shape with every `BARE_DELETE_ACTIONS` action stripped."""
    engine = _engine(database)
    bare_action_metadata(*BARE_DELETE_ACTIONS).create_all(engine)
    engine.dispose()


@pytest.fixture
def bare(database: Path, make_state: StateMaker) -> Path:
    """
    A database at the pre-migration foreign key shape.

    Built with every action in `BARE_DELETE_ACTIONS` stripped, which is
    what `create_all` produced before those actions reached the models.
    The columns from the previous revision are all present, so that
    revision is a no-op here and only the foreign key rebuild runs.
    """
    return make_state("bare", _build_bare, database)


# ── Repairing A Drifted Database ──────────────────────────────────────────────

class TestUpgradeFromLegacySchema:
    """
    `alembic upgrade head` against a database missing the mixin columns.

    This is the reported failure, reconstructed: the content sync's first
    read of `series` raised `no such column: series.deleted_at` because
    the column had never reached the existing table.
    """

    def test_legacy_fixture_reproduces_the_drift(self, legacy: Path) -> None:
        """
        The starting point really is broken.

        Without this the repair tests below could pass against an
        already-correct database and prove nothing.
        """
        drift = _drift(legacy)

        assert ("series", "deleted_at") in drift.missing_columns
        assert len(drift.missing_columns) == len(LEGACY_GAPS)

    def test_upgrade_closes_the_drift(self, legacy: Path, config: Config) -> None:
        """
        After `upgrade head` the schema matches the models exactly.
        """
        command.upgrade(config, "head")

        assert not _drift(legacy)

    @pytest.mark.parametrize(("table", "column"), LEGACY_GAPS)
    def test_each_missing_column_is_added(
        self,
        legacy: Path,
        config: Config,
        table:  str,
        column: str,
    ) -> None:
        """
        Every column the mixins introduced arrives, per table.
        """
        command.upgrade(config, "head")

        assert column in _columns(legacy, table)

    def test_existing_rows_survive(self, legacy: Path, config: Config) -> None:
        """
        The upgrade migrates data, it does not start over.

        `print_sequence` is rebuilt rather than altered — SQLite refuses
        `ADD COLUMN` for a `CURRENT_TIMESTAMP` default — and a rebuild is
        where rows get dropped on the floor if the copy is wrong.
        """
        engine = _engine(legacy)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO series (id, name, category, era, weight, release_date)"
                    " VALUES ('tcg-base', 'Original', 'official', 1, 1.0, '1999-01-09')"
                )
            )
        engine.dispose()

        command.upgrade(config, "head")

        engine = _engine(legacy)
        with engine.connect() as conn:
            rows = conn.execute(text("SELECT id, name, deleted_at FROM series")).all()
        engine.dispose()

        assert rows == [("tcg-base", "Original", None)]

    def test_rebuilt_table_keeps_its_check_constraint(
        self,
        legacy: Path,
        config: Config,
    ) -> None:
        """
        `print_sequence` keeps `ck_print_sequence_non_negative`.

        Rebuilding a table under SQLite means writing its constraints out
        again by hand, and a constraint quietly lost in that copy leaves
        no trace until bad data is already stored.
        """
        command.upgrade(config, "head")

        engine = _engine(legacy)
        try:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO prints (id, variant, flags, chance, card_id)"
                        " VALUES ('p1', 'normal', 0, 1.0, 'c1')"
                    )
                )
            with pytest.raises(IntegrityError):
                with engine.begin() as conn:
                    conn.execute(
                        text(
                            "INSERT INTO print_sequence (print_id, last_sequence)"
                            " VALUES ('p1', -1)"
                        )
                    )
        finally:
            engine.dispose()


# ── A Database That Does Not Exist Yet ────────────────────────────────────────

class TestUpgradeOnEmptyDatabase:
    """
    `alembic upgrade head` before any table exists.

    Startup runs migrations *first* and `create_all` second, so on a
    fresh install every revision runs against an empty database. A
    migration that assumes its table is there takes the whole bot down
    on first launch, which is worse than the bug it was written to fix.
    """

    def test_upgrade_does_not_raise(self, database: Path, config: Config) -> None:
        """
        The revisions run clean with nothing to alter.
        """
        command.upgrade(config, "head")

    def test_create_all_afterwards_leaves_no_drift(
        self,
        database: Path,
        config:   Config,
    ) -> None:
        """
        The real startup order — migrate, then create_all — is correct.
        """
        command.upgrade(config, "head")

        engine = _engine(database)
        Base.metadata.create_all(engine)
        engine.dispose()

        assert not _drift(database)


# ── Repeatability ─────────────────────────────────────────────────────────────

class TestUpgradeIsRepeatable:
    """
    Running the migrations more than once, and running them backwards.
    """

    def test_upgrade_on_an_already_current_database(
        self,
        legacy: Path,
        config: Config,
    ) -> None:
        """
        A second `upgrade head` is a no-op, not a duplicate-column error.
        """
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        assert not _drift(legacy)

    def test_downgrade_then_upgrade_restores_the_schema(
        self,
        legacy: Path,
        config: Config,
    ) -> None:
        """
        The round trip ends where it started.

        A downgrade that cannot be re-applied is a migration nobody can
        safely roll back.
        """
        command.upgrade(config, "head")
        command.downgrade(config, "base")

        assert _drift(legacy).missing_columns

        command.upgrade(config, "head")

        assert not _drift(legacy)


# ── Restoring Delete Actions ──────────────────────────────────────────────────

class TestForeignKeyActions:
    """
    `alembic upgrade head` against foreign keys built without their
    declared `ON DELETE` action.

    A foreign key's action cannot be altered in place under SQLite, so
    this revision rebuilds five tables and copies their rows. Everything
    below is there because a rebuild is the operation most likely to lose
    something on the way across.
    """

    def test_bare_fixture_reproduces_the_drift(self, bare: Path) -> None:
        """
        The starting point really is missing every action.
        """
        assert _delete_actions(bare) == dict.fromkeys(BARE_DELETE_ACTIONS, None)

    @pytest.mark.parametrize(
        ("table", "column", "action"),
        [(table, column, action) for (table, column), action in BARE_DELETE_ACTIONS.items()],
    )
    def test_each_action_is_restored(
        self,
        bare:   Path,
        config: Config,
        table:  str,
        column: str,
        action: str,
    ) -> None:
        """
        Every foreign key ends up with the action its model declares.
        """
        command.upgrade(config, "head")

        assert _delete_actions(bare)[table, column] == action

    def test_upgrade_closes_the_drift(self, bare: Path, config: Config) -> None:
        """
        Nothing is left disagreeing with the models afterwards.
        """
        command.upgrade(config, "head")

        assert not _drift(bare)

    def test_column_indexes_survive_the_rebuild(
        self,
        bare:   Path,
        config: Config,
    ) -> None:
        """
        `copies` keeps both of its indexes.

        Alembic's batch mode skips indexes declared as `Column(index=True)`
        rather than `Index(...)` when it rebuilds a table, and `copies`
        declares both of its that way — so without the revision putting
        them back explicitly, this rebuild silently drops the indexes
        behind every grade and originator lookup.
        """
        assert {"ix_copies_grade", "ix_copies_originator_id"} <= _indexes(bare, "copies")

        command.upgrade(config, "head")

        assert {"ix_copies_grade", "ix_copies_originator_id"} <= _indexes(bare, "copies")

    def test_unique_and_check_constraints_survive_the_rebuild(
        self,
        bare:   Path,
        config: Config,
    ) -> None:
        """
        `copies` keeps the constraints that guard its own invariants.

        A UNIQUE lost in a rebuild does not fail anything at the time —
        it just stops preventing the duplicate it existed to prevent.
        """
        command.upgrade(config, "head")

        engine = _engine(bare)
        try:
            names = {
                constraint["name"]
                for constraint in inspect(engine).get_check_constraints("copies")
            }
            unique = {
                constraint["name"]
                for constraint in inspect(engine).get_unique_constraints("copies")
            }
        finally:
            engine.dispose()

        assert "ck_copy_grade_range" in names
        assert {"uq_copy_player_tag", "uq_copy_print_sequence"} <= unique

    def test_existing_rows_survive(self, bare: Path, config: Config) -> None:
        """
        The rebuild carries the content chain across intact.
        """
        engine = _engine(bare)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO series (id, name, category, era, weight, release_date)"
                    " VALUES ('tcg-base', 'Original', 'official', 1, 1.0, '1999-01-09')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO expansions"
                    " (id, name, code, type, series_id, release_date, weight)"
                    " VALUES ('base1', 'Base Set', 'BS', 'standard', 'tcg-base',"
                    " '1999-01-09', 1.0)"
                )
            )
        engine.dispose()

        command.upgrade(config, "head")

        engine = _engine(bare)
        with engine.connect() as conn:
            rows = conn.execute(
                text("SELECT id, name, series_id FROM expansions")
            ).all()
        engine.dispose()

        assert rows == [("base1", "Base Set", "tcg-base")]

    def test_cascade_takes_effect(self, bare: Path, config: Config) -> None:
        """
        Deleting a player removes their copies, instead of failing.

        This is the one action whose absence actually changed behaviour:
        with no `ON DELETE` clause SQL falls back to NO ACTION, which
        blocks the delete rather than cascading it. The assertion before
        the upgrade records that broken behaviour so the fix is visible
        as a change, not just as a schema string.
        """
        def insert_player_with_a_copy(conn) -> None:
            conn.execute(
                text(
                    "INSERT INTO series (id, name, category, era, weight, release_date)"
                    " VALUES ('tcg-base', 'Original', 'official', 1, 1.0, '1999-01-09')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO expansions"
                    " (id, name, code, type, series_id, release_date, weight)"
                    " VALUES ('base1', 'Base Set', 'BS', 'standard', 'tcg-base',"
                    " '1999-01-09', 1.0)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO sets"
                    " (id, name, is_subset, expansion_id, printed_total, weight)"
                    " VALUES ('base1', 'Base Set', 0, 'base1', '102', 1.0)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO cards (id, name, number, rarity, is_secret,"
                    " supertype, subtypes, weight, set_id)"
                    " VALUES ('base1-4', 'Charizard', '4', 'rare', 0,"
                    " 'pokemon', 0, 1.0, 'base1')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO prints (id, variant, flags, chance, card_id)"
                    " VALUES ('base1-4', NULL, 0, 1.0, 'base1-4')"
                )
            )
            conn.execute(text("INSERT INTO players (id) VALUES (1)"))
            conn.execute(
                text(
                    "INSERT INTO copies (id, tag, card_id, print_id, player_id,"
                    " source, print_sequence, originator_id, state)"
                    " VALUES ('0123456789abcdef0123456789abcdef', 'TAG1',"
                    " 'base1-4', 'base1-4', 1, 'draw', 1, 1, 'owned')"
                )
            )

        engine = _engine(bare)
        with engine.begin() as conn:
            insert_player_with_a_copy(conn)

        # Before: the delete is refused, leaving the player in place.
        with engine.begin() as conn:
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
            with pytest.raises(IntegrityError):
                conn.execute(text("DELETE FROM players WHERE id = 1"))
        engine.dispose()

        command.upgrade(config, "head")

        engine = _engine(bare)
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql("PRAGMA foreign_keys=ON")
                conn.execute(text("DELETE FROM players WHERE id = 1"))

            with engine.connect() as conn:
                players = conn.execute(text("SELECT COUNT(*) FROM players")).scalar()
                copies  = conn.execute(text("SELECT COUNT(*) FROM copies")).scalar()
        finally:
            engine.dispose()

        assert (players, copies) == (0, 0)

    def test_restrict_still_blocks_a_parent_delete(
        self,
        bare:   Path,
        config: Config,
    ) -> None:
        """
        A series with expansions still cannot be deleted.

        RESTRICT is what `SeriesRepository` leans on to raise
        `DeleteRestrictedError`, and a rebuild that dropped the foreign
        key altogether would turn that guard into a silent cascade.
        """
        command.upgrade(config, "head")

        engine = _engine(bare)
        try:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO series (id, name, category, era, weight, release_date)"
                        " VALUES ('tcg-base', 'Original', 'official', 1, 1.0, '1999-01-09')"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO expansions"
                        " (id, name, code, type, series_id, release_date, weight)"
                        " VALUES ('base1', 'Base Set', 'BS', 'standard', 'tcg-base',"
                        " '1999-01-09', 1.0)"
                    )
                )

            with engine.begin() as conn:
                conn.exec_driver_sql("PRAGMA foreign_keys=ON")
                with pytest.raises(IntegrityError):
                    conn.execute(text("DELETE FROM series WHERE id = 'tcg-base'"))
        finally:
            engine.dispose()

    def test_upgrade_on_an_already_current_database(
        self,
        bare:   Path,
        config: Config,
    ) -> None:
        """
        A second `upgrade head` leaves the schema alone.
        """
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        assert not _drift(bare)

    def test_downgrade_then_upgrade_restores_the_actions(
        self,
        bare:   Path,
        config: Config,
    ) -> None:
        """
        The round trip strips the actions and puts them back.
        """
        command.upgrade(config, "head")
        command.downgrade(config, "b8d37670e454")

        assert _delete_actions(bare) == dict.fromkeys(BARE_DELETE_ACTIONS, None)

        command.upgrade(config, "head")

        assert _delete_actions(bare) == dict(BARE_DELETE_ACTIONS)
        assert not _drift(bare)

    def test_downgrade_leaves_actions_that_were_never_bare(
        self,
        bare:   Path,
        config: Config,
    ) -> None:
        """
        A downgrade restores the old shape, not a stripped-of-everything
        one — `copies.card_id` and `copies.print_id` always had RESTRICT.
        """
        command.upgrade(config, "head")
        command.downgrade(config, "b8d37670e454")

        engine = _engine(bare)
        try:
            actions = {
                tuple(key["constrained_columns"]): (key.get("options") or {}).get("ondelete")
                for key in inspect(engine).get_foreign_keys("copies")
            }
        finally:
            engine.dispose()

        assert actions[("card_id",)]  == "RESTRICT"
        assert actions[("print_id",)] == "RESTRICT"
        assert actions[("player_id",)] is None


# ── A Database From Before The Payment Log ────────────────────────────────────

PAYMENT_TABLE = "payment_history"

# What `f7a1d6e35c92` has to produce, so a migrated database and a
# `create_all` one are the same shape. Named rather than reflected from
# the model, because the point is that the revision spells them out: an
# index `create_table` named for itself would differ between the two
# paths and `compare_schema` does not look at index names.
PAYMENT_INDEXES = {
    "ix_payment_history_player_id",
    "ix_payment_history_type",
    "ix_payment_history_currency",
    "ix_payment_history_counterparty_id",
}


def _build_prepayment(database: Path) -> None:
    """Build the shape `payment_history` is missing from."""
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE {PAYMENT_TABLE}"))

    engine.dispose()


@pytest.fixture
def prepayment(database: Path, make_state: StateMaker) -> Path:
    """
    A database at the shape before the payment log existed.

    Built from the current models and then cut back: `payment_history`
    is dropped, leaving what a database created before the table landed
    looks like. The table has no foreign keys, so nothing else needs
    cutting with it.
    """
    return make_state("prepayment", _build_prepayment, database)


class TestUpgradeAddsThePaymentLog:
    """
    `alembic upgrade head` against a database missing `payment_history`.

    The one case revision `f7a1d6e35c92` exists for, and the one no
    other test in this module reaches: `TestUpgradeOnEmptyDatabase`
    exercises the guard that makes the revision step aside, so without
    this the `create_table` body would never run.
    """

    def test_the_fixture_reproduces_the_gap(self, prepayment: Path) -> None:
        """
        The starting point is a database genuinely without the table.
        """
        engine = _engine(prepayment)
        try:
            assert PAYMENT_TABLE not in inspect(engine).get_table_names()
        finally:
            engine.dispose()

    def test_upgrade_creates_the_table(
        self,
        prepayment: Path,
        config:     Config,
    ) -> None:
        """
        The revision closes the gap it was written for.
        """
        command.upgrade(config, "head")

        engine = _engine(prepayment)
        try:
            assert PAYMENT_TABLE in inspect(engine).get_table_names()
        finally:
            engine.dispose()

        assert not _drift(prepayment)

    def test_the_indexes_match_what_create_all_would_build(
        self,
        prepayment: Path,
        config:     Config,
    ) -> None:
        """
        `compare_schema` never looks at an index, so this is the only
        thing holding the two creation paths to the same index names.
        """
        command.upgrade(config, "head")

        assert _indexes(prepayment, PAYMENT_TABLE) == PAYMENT_INDEXES

    def test_the_nonzero_constraint_survives_the_create(
        self,
        prepayment: Path,
        config:     Config,
    ) -> None:
        """
        A check constraint declared in a revision is easy to leave out,
        and nothing else would notice: the column is nullable-free and
        an accepted zero would read as an ordinary row.
        """
        command.upgrade(config, "head")

        engine = _engine(prepayment)
        try:
            with pytest.raises(IntegrityError):
                with engine.begin() as conn:
                    conn.execute(
                        text(
                            f"INSERT INTO {PAYMENT_TABLE}"
                            " (player_id, type, currency, amount, balance)"
                            " VALUES (1, 'transfer', 'coin', 0, 5)"
                        )
                    )
        finally:
            engine.dispose()

    def test_upgrade_on_an_already_current_database(
        self,
        prepayment: Path,
        config:     Config,
    ) -> None:
        """
        A second `upgrade head` is a no-op, not a duplicate-table error.
        """
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        assert not _drift(prepayment)

    def test_downgrade_then_upgrade_restores_the_table(
        self,
        prepayment: Path,
        config:     Config,
    ) -> None:
        """
        The round trip drops the table and puts it back, indexes
        included — a downgrade that orphaned its indexes would make the
        next upgrade fail on a name that already exists.
        """
        command.upgrade(config, "head")
        command.downgrade(config, "e5b8c2f14a76")

        engine = _engine(prepayment)
        try:
            assert PAYMENT_TABLE not in inspect(engine).get_table_names()
        finally:
            engine.dispose()

        command.upgrade(config, "head")

        assert _indexes(prepayment, PAYMENT_TABLE) == PAYMENT_INDEXES
        assert not _drift(prepayment)


# ── A Database From Before Settings Took A Value Column ───────────────────────

SETTINGS_TABLE = "player_settings"

# The table as `a9c4e71b58d3` created it: one boolean per changed
# setting. Written out rather than reflected, because the point is to
# reconstruct a shape the models no longer describe.
V1_SETTINGS = (
    f"CREATE TABLE {SETTINGS_TABLE} ("
    " player_id BIGINT NOT NULL,"
    " setting VARCHAR NOT NULL,"
    " enabled BOOLEAN NOT NULL,"
    " created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,"
    " updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,"
    " PRIMARY KEY (player_id, setting),"
    " FOREIGN KEY(player_id) REFERENCES players (id) ON DELETE CASCADE"
    ")"
)

# One row per case the revision has to handle: a setting that was
# renamed, one that kept its name, and two it retires.
V1_ROWS = (
    ("allow_broadcasts", 0),
    ("level_up_messages", 1),
    ("notify_lottery_results", 0),
    ("trade_offers", 1),
)

PLAYER_ID = 770_001

# The revision whose work the cases below assert. They stop here
# rather than at head, because `f4c7a1e38b02` collapses the very
# column this one introduces.
VALUE_COLUMN = "a1d94c73e2b6"


def _build_presettings(database: Path) -> None:
    """Build the v1 settings table, filled with one row per case."""
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE {SETTINGS_TABLE}"))
        conn.execute(text(V1_SETTINGS))
        conn.execute(
            text("INSERT INTO players (id) VALUES (:id)"),
            {"id": PLAYER_ID},
        )
        for setting, enabled in V1_ROWS:
            conn.execute(
                text(
                    f"INSERT INTO {SETTINGS_TABLE}"
                    " (player_id, setting, enabled)"
                    " VALUES (:player, :setting, :enabled)"
                ),
                {"player": PLAYER_ID, "setting": setting, "enabled": enabled},
            )

    engine.dispose()


@pytest.fixture
def presettings(database: Path, make_state: StateMaker) -> Path:
    """
    A database holding settings rows at the v1 boolean shape.

    Built from the current models, then `player_settings` is replaced
    with the shape it had before `a1d94c73e2b6` and filled with one row
    per case the revision handles. A player row goes in first, because
    the foreign key refuses an ID with no account.
    """
    return make_state("presettings", _build_presettings, database)


def _stored_settings(database: Path) -> dict[str, str]:
    """Each setting slug the table holds, mapped to its stored value."""
    engine = _engine(database)
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(f"SELECT setting, value FROM {SETTINGS_TABLE}"),
            ).all()
    finally:
        engine.dispose()
    return dict(rows)


class TestUpgradeSettingsToAValueColumn:
    """
    `alembic upgrade head` against a database with v1 settings rows.

    Revision `a1d94c73e2b6` swaps a boolean column for a text one so
    one table can hold `PLAY_MODE` alongside the toggles, and resettles
    the rows onto the v2 member names. The rename half has to carry a
    player's choice across; the retire half has to delete, because
    `StringEnum(Setting)` raises on a slug it cannot map and one
    orphaned row would fail every read of that player's settings.
    """

    def test_the_fixture_reproduces_the_old_shape(
        self,
        presettings: Path,
    ) -> None:
        """
        The starting point really is the boolean column.

        Without this the assertions below could run against an
        already-migrated table and prove nothing.
        """
        columns = _columns(presettings, SETTINGS_TABLE)

        assert "enabled" in columns
        assert "value" not in columns

    def test_upgrade_leaves_no_drift(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        """
        A migrated table and a `create_all` one are the same shape.
        """
        command.upgrade(config, "head")

        assert not _drift(presettings)

    def test_the_boolean_column_is_gone(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, VALUE_COLUMN)

        assert _columns(presettings, SETTINGS_TABLE) == {
            "player_id",
            "setting",
            "value",
            "created_at",
            "updated_at",
        }

    def test_a_renamed_setting_keeps_the_players_choice(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        """
        `allow_broadcasts` was off, so `draw_broadcast` is off.

        The rename is not a reset: it is the same preference about the
        same thing, renamed to say which feature page it sits on. A
        player who turned broadcasts off must not find them back on.
        """
        command.upgrade(config, VALUE_COLUMN)

        assert _stored_settings(presettings)["draw_broadcast"] == "false"

    def test_a_setting_that_kept_its_name_keeps_its_value(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, VALUE_COLUMN)

        assert _stored_settings(presettings)["level_up_messages"] == "true"

    def test_a_retired_setting_is_deleted(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        """
        No row survives for a slug v2 no longer defines.

        `setting` is a `StringEnum(Setting)`, so a leftover row does
        not merely read as stale — it raises `DatabaseDecodeError` and
        takes down every read of that player's settings, including the
        ones that still exist.
        """
        command.upgrade(config, VALUE_COLUMN)
        stored = _stored_settings(presettings)

        assert "notify_lottery_results" not in stored
        assert "trade_offers" not in stored

    def test_only_the_expected_rows_remain(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, VALUE_COLUMN)

        assert _stored_settings(presettings) == {
            "draw_broadcast":    "false",
            "level_up_messages": "true",
        }

    def test_every_surviving_slug_is_a_member(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        """
        The repositories can read the migrated table at all.

        The assertion the revision exists to make true, stated against
        the enum rather than against a list of slugs — so a member
        renamed later without a revision fails here.
        """
        command.upgrade(config, VALUE_COLUMN)
        slugs = set(_stored_settings(presettings))

        assert slugs <= {setting.value for setting in Setting}

    def test_the_rebuilt_table_keeps_its_cascade(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        """
        Deleting the player still takes their settings with them.

        The table is rebuilt to drop a column, and SQLite batch mode
        reflects the foreign key rather than reading the model —
        losing `ON DELETE CASCADE` is the breakage `3bc3f4270204`
        already had to undo once.
        """
        command.upgrade(config, VALUE_COLUMN)

        engine = _engine(presettings)
        try:
            with engine.begin() as conn:
                conn.execute(text("PRAGMA foreign_keys = ON"))
                conn.execute(
                    text("DELETE FROM players WHERE id = :id"),
                    {"id": PLAYER_ID},
                )
        finally:
            engine.dispose()

        assert _stored_settings(presettings) == {}

    def test_a_mode_can_be_stored_afterwards(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        """
        The whole reason for the swap: one column holding both types.
        """
        command.upgrade(config, VALUE_COLUMN)

        engine = _engine(presettings)
        try:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        f"INSERT INTO {SETTINGS_TABLE}"
                        " (player_id, setting, value)"
                        " VALUES (:player, 'play_mode', 'mobile')"
                    ),
                    {"player": PLAYER_ID},
                )
        finally:
            engine.dispose()

        assert _stored_settings(presettings)["play_mode"] == "mobile"

    def test_downgrade_restores_the_boolean_column(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        """
        The renames reverse; the deletes do not.

        A deleted row is gone for good, which the revision's docstring
        states rather than pretending otherwise. What a downgrade owes
        is that the surviving rows read correctly at the old shape.
        """
        command.upgrade(config, "head")
        command.downgrade(config, "c4e2f9b71d58")

        columns = _columns(presettings, SETTINGS_TABLE)

        assert "enabled" in columns
        assert "value" not in columns

        engine = _engine(presettings)
        try:
            with engine.connect() as conn:
                rows = conn.execute(
                    text(f"SELECT setting, enabled FROM {SETTINGS_TABLE}"),
                ).all()
        finally:
            engine.dispose()

        assert dict(rows) == {
            "allow_broadcasts":  0,
            "level_up_messages": 1,
        }

    def test_upgrade_on_an_already_current_database_is_a_no_op(
        self,
        presettings: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        assert not _drift(presettings)


# ── A Database From Before The Settings Collapse ──────────────────────────────

# `player_settings` as `a1d94c73e2b6` left it: one row per setting, the
# stored form in a text column.
V2_SETTINGS = (
    f"CREATE TABLE {SETTINGS_TABLE} ("
    " player_id BIGINT NOT NULL,"
    " setting VARCHAR NOT NULL,"
    " value VARCHAR(16) NOT NULL,"
    " created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,"
    " updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,"
    " PRIMARY KEY (player_id, setting),"
    " FOREIGN KEY(player_id) REFERENCES players (id) ON DELETE CASCADE"
    ")"
)

# One row per case the collapse handles, as `(player, setting, value)`:
# a choice and a toggle that each earn a column, a setting that earns
# none, and a player whose only row is the one the revision retires.
#
# These cases migrate to `head` rather than stopping at the collapse,
# so the setting standing for "earns no column" has to be one no later
# revision promotes either. `public_balances` is listed nowhere and
# has no consumer, which is what makes it the durable choice.
#
# `America/Los_Angeles` is nineteen characters, which the old
# `VARCHAR(16)` never fitted. SQLite does not enforce the length, so
# the row exists today and the collapse is what lifts the cap.
V2_ROWS = (
    (880_001, "account_timezone",  "America/Los_Angeles"),
    (880_001, "level_up_messages", "false"),
    (880_001, "public_balances",   "false"),
    (880_001, "play_mode",         "pc"),
    (880_002, "public_balances",   "false"),
    (880_003, "play_mode",         "mobile"),
)

COLLAPSE_PLAYERS = (880_001, 880_002, 880_003)

# The revision before the collapse, for the downgrade case.
BEFORE_COLLAPSE = "e9b2f47c1a65"


def _build_precollapse(database: Path) -> None:
    """Build the row-per-setting table, filled from `V2_ROWS`."""
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE {SETTINGS_TABLE}"))
        conn.execute(text(V2_SETTINGS))
        for player_id in COLLAPSE_PLAYERS:
            conn.execute(
                text("INSERT INTO players (id) VALUES (:id)"),
                {"id": player_id},
            )
        for player_id, setting, value in V2_ROWS:
            conn.execute(
                text(
                    f"INSERT INTO {SETTINGS_TABLE}"
                    " (player_id, setting, value)"
                    " VALUES (:player, :setting, :value)"
                ),
                {"player": player_id, "setting": setting, "value": value},
            )

    engine.dispose()


@pytest.fixture
def precollapse(database: Path, make_state: StateMaker) -> Path:
    """
    A database holding settings rows at the row-per-setting shape.

    Built from the current models, then `player_settings` is replaced
    with the shape it had before `f4c7a1e38b02` and filled from
    `V2_ROWS`. The player rows go in first, because the foreign key
    refuses an ID with no account.
    """
    return make_state("precollapse", _build_precollapse, database)


def _collapsed(database: Path) -> dict[int, dict]:
    """Each player's collapsed row, mapped by player ID."""
    engine = _engine(database)
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT player_id, account_timezone, level_up_messages,"
                    f" payment_receipts, extras FROM {SETTINGS_TABLE}"
                ),
            ).all()
    finally:
        engine.dispose()

    return {
        row[0]: dict(
            account_timezone  = row[1],
            level_up_messages = row[2],
            payment_receipts  = row[3],
            extras            = json.loads(row[4]),
        )
        for row in rows
    }


def _unfolded(database: Path) -> set[tuple]:
    """Every `(player, setting, value)` the row-per-setting shape holds."""
    engine = _engine(database)
    try:
        with engine.connect() as conn:
            return {
                tuple(row)
                for row in conn.execute(
                    text(
                        "SELECT player_id, setting, value"
                        f" FROM {SETTINGS_TABLE}"
                    ),
                )
            }
    finally:
        engine.dispose()


class TestCollapseSettingsToOneRow:
    """
    `alembic upgrade head` against a database with a row per setting.

    Revision `f4c7a1e38b02` folds each player's rows into one and
    splits it two ways: a setting something reads goes to a column of
    its own, and the rest to `extras`. It is the only revision in the
    chain that both rewrites every row of a table and drops rows
    outright, so a fold that loses a preference is what these cases
    watch for.
    """

    def test_the_fixture_reproduces_the_old_shape(
        self,
        precollapse: Path,
    ) -> None:
        """
        The starting point really is the row-per-setting table.

        Without this the assertions below could run against an
        already-collapsed table and prove nothing.
        """
        columns = _columns(precollapse, SETTINGS_TABLE)

        assert "setting" in columns
        assert "extras" not in columns

    def test_upgrade_leaves_no_drift(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        """
        A migrated table and a `create_all` one are the same shape.
        """
        command.upgrade(config, "head")

        assert not _drift(precollapse)

    def test_one_row_per_player_who_had_one(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        """
        Every player keeps a row, bar one who held only `play_mode`.

        The retired rows go before the fold, so a player with nothing
        else is left with nothing to fold and no row at all.
        """
        command.upgrade(config, "head")

        assert set(_collapsed(precollapse)) == {880_001, 880_002}

    def test_a_promoted_setting_lands_in_its_column(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, "head")
        row = _collapsed(precollapse)[880_001]

        assert row["account_timezone"] == "America/Los_Angeles"
        assert row["payment_receipts"] is None

        # `a2f5c81d3e47` runs too, because this class migrates to
        # `head` rather than stopping at the collapse. The stored
        # `false` arrives in the column and is then converted, so the
        # text is this chain's evidence that both revisions ran.
        assert row["level_up_messages"] == "off"

    def test_everything_else_lands_in_extras(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, "head")
        collapsed = _collapsed(precollapse)

        assert collapsed[880_001]["extras"] == {"public_balances": "false"}
        assert collapsed[880_002]["extras"] == {"public_balances": "false"}

    def test_no_extras_key_names_a_column(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        """
        A value that failed to reach its column would sit in `extras`.

        The fold writes a promoted slug to its column and leaves it out
        of the object, so a key naming a column is a value the
        repository would read as unset.
        """
        command.upgrade(config, "head")
        columns = _columns(precollapse, SETTINGS_TABLE)

        for row in _collapsed(precollapse).values():
            assert not columns & set(row["extras"])

    def test_the_retired_setting_is_deleted(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, "head")

        for row in _collapsed(precollapse).values():
            assert "play_mode" not in row["extras"]

    def test_the_collapsed_table_keeps_its_cascade(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        """
        Deleting the player still takes their settings with them.

        The table is dropped and rebuilt, so the cascade is written out
        again rather than reflected. Losing it is the breakage
        `3bc3f4270204` already had to undo once.
        """
        command.upgrade(config, "head")

        engine = _engine(precollapse)
        try:
            with engine.begin() as conn:
                conn.execute(text("PRAGMA foreign_keys = ON"))
                conn.execute(
                    text("DELETE FROM players WHERE id = :id"),
                    {"id": 880_001},
                )
        finally:
            engine.dispose()

        assert 880_001 not in _collapsed(precollapse)

    def test_downgrade_restores_every_surviving_row(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        """
        The fold reverses; the retired rows do not come back.

        What a downgrade owes is every preference that survived the way
        up, each back in a row of its own.
        """
        command.upgrade(config, "head")
        command.downgrade(config, BEFORE_COLLAPSE)

        assert _unfolded(precollapse) == {
            row for row in V2_ROWS
            if row[1] != "play_mode"
        }

    def test_upgrade_on_an_already_current_database_is_a_no_op(
        self,
        precollapse: Path,
        config:      Config,
    ) -> None:
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        assert not _drift(precollapse)


# ── A Database From Before A Setting Was Promoted ─────────────────────────────

# Promoting a setting is the same three steps every time: add a
# nullable column named for its slug, copy any value the player had
# out of `extras`, and remove the key. One revision per feature runs
# them over a different set of slugs, so the cases are written once
# here and each revision's class states what it promotes.


def _prepromotion(
    database: Path,
    promoted: Sequence[str],
    seed:     Mapping[int, Mapping[str, str]],
) -> None:
    """
    A database at the shape before `promoted` had columns of its own.

    Built from the current models and then cut back down, the way the
    `legacy` fixture is: the promoted columns are dropped, and every
    seeded player's overrides go into `extras`, which is the only
    place the schema of that day could hold them.
    """
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        for slug in promoted:
            conn.execute(
                text(f"ALTER TABLE {SETTINGS_TABLE} DROP COLUMN {slug}"),
            )

        for player_id, extras in seed.items():
            conn.execute(
                text("INSERT INTO players (id) VALUES (:id)"),
                {"id": player_id},
            )
            conn.execute(
                text(
                    f"INSERT INTO {SETTINGS_TABLE} (player_id, extras)"
                    " VALUES (:player, :extras)",
                ),
                {"player": player_id, "extras": json.dumps(dict(extras))},
            )

    engine.dispose()


def _promoted(database: Path, columns: Sequence[str]) -> dict[int, dict]:
    """Each player's promoted columns and `extras`, mapped by ID."""
    held   = ", ".join(columns)
    engine = _engine(database)

    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"SELECT player_id, {held}, extras"
                    f" FROM {SETTINGS_TABLE}",
                ),
            ).all()
    finally:
        engine.dispose()

    return {
        row[0]: dict(
            zip(columns, row[1:-1]),
            extras = json.loads(row[-1] or "{}"),
        )
        for row in rows
    }


def _stored_extras(database: Path) -> dict[int, dict]:
    """Each player's `extras` object, mapped by ID."""
    engine = _engine(database)

    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(f"SELECT player_id, extras FROM {SETTINGS_TABLE}"),
            ).all()
    finally:
        engine.dispose()

    return {row[0]: json.loads(row[1] or "{}") for row in rows}


class PromotionContract:
    """
    `alembic upgrade head` against a database predating one promotion.

    Pins both halves of the recipe and the downgrade that reverses
    them. A value left behind in `extras` is the failure worth
    catching: the repository stops reading the key the moment the
    column exists, so the player's choice would revert to the default
    with nothing raised.

    Usage
    -----
    Subclass and state the revision before this one, the slugs it
    promotes, which of those a player could already have stored, and
    the overrides to seed::

        class TestPromoteTheProfileSettings(PromotionContract):
            PREVIOUS = "f4c7a1e38b02"
            PROMOTED = ("public_profile", "public_views")
            STORED   = ("public_views",)
            SEED     = {890_001: {"public_views": "false"}}

    `SEED` holds only slugs this revision promotes and slugs no
    revision does, so an earlier promotion in the chain finds nothing
    of its own to move.
    """

    PREVIOUS: ClassVar[str]
    PROMOTED: ClassVar[tuple[str, ...]]
    STORED:   ClassVar[tuple[str, ...]]
    SEED:     ClassVar[Mapping[int, Mapping[str, str]]]

    @pytest.fixture
    def prepromotion(
        self,
        database:   Path,
        make_state: StateMaker,
    ) -> Path:
        """The database at the shape before this revision."""
        def build(template: Path) -> None:
            _prepromotion(template, self.PROMOTED, self.SEED)

        state = "-".join(("prepromotion", *self.PROMOTED))
        return make_state(state, build, database)

    def test_the_fixture_reproduces_the_old_shape(
        self,
        prepromotion: Path,
    ) -> None:
        """
        The starting point really is the pre-promotion table.

        Without this every case below could run against a table that
        already carries the columns and prove nothing.
        """
        columns = _columns(prepromotion, SETTINGS_TABLE)

        assert not columns & set(self.PROMOTED)

    def test_upgrade_leaves_no_drift(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        command.upgrade(config, "head")

        assert not _drift(prepromotion)

    def test_every_promoted_setting_gets_its_column(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        command.upgrade(config, "head")
        columns = _columns(prepromotion, SETTINGS_TABLE)

        assert set(self.PROMOTED) <= columns

    def test_a_stored_value_lands_in_its_column(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        command.upgrade(config, "head")
        promoted = _promoted(prepromotion, self.PROMOTED)
        read     = 0

        for player_id, extras in self.SEED.items():
            for slug in self.STORED:
                if slug not in extras:
                    continue
                held = promoted[player_id][slug]
                assert bool(held) is (extras[slug] == "true")
                read += 1

        # A seed storing nothing would pass the loop above without
        # reading a single column.
        assert read

    def test_a_setting_the_player_never_chose_reads_as_unset(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        # NULL is what keeps a retuned default moving a player who
        # never made a choice of their own.
        command.upgrade(config, "head")
        promoted = _promoted(prepromotion, self.PROMOTED)

        for player_id, extras in self.SEED.items():
            for slug in self.PROMOTED:
                if slug in extras:
                    continue
                assert promoted[player_id][slug] is None

    def test_no_extras_key_names_a_column(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        command.upgrade(config, "head")
        columns = _columns(prepromotion, SETTINGS_TABLE)

        for extras in _stored_extras(prepromotion).values():
            assert not columns & set(extras)

    def test_a_setting_with_no_column_keeps_its_key(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        command.upgrade(config, "head")
        stored = _stored_extras(prepromotion)

        for player_id, extras in self.SEED.items():
            assert stored[player_id] == {
                slug: text for slug, text in extras.items()
                if slug not in self.PROMOTED
            }

    def test_downgrade_puts_every_value_back_in_extras(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        """
        What went up comes down, in the form it was stored in.

        A downgrade that only dropped the columns would lose every
        choice the upgrade moved.
        """
        command.upgrade(config, "head")
        command.downgrade(config, self.PREVIOUS)

        assert _stored_extras(prepromotion) == {
            player_id: dict(extras)
            for player_id, extras in self.SEED.items()
        }

    def test_downgrade_drops_every_promoted_column(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        command.upgrade(config, "head")
        command.downgrade(config, self.PREVIOUS)
        columns = _columns(prepromotion, SETTINGS_TABLE)

        assert not columns & set(self.PROMOTED)

    def test_upgrade_on_an_already_current_database_is_a_no_op(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        command.upgrade(config, "head")
        before = _promoted(prepromotion, self.PROMOTED)
        command.upgrade(config, "head")

        assert _promoted(prepromotion, self.PROMOTED) == before
        assert not _drift(prepromotion)


class TestPromoteTheProfileSettings(PromotionContract):
    """
    Revision `b1f6d3e82a47`, the profile page's two settings.

    `public_views` is an existing member and takes the copy-out;
    `public_profile` arrives with the release and has nothing to move.
    """

    PREVIOUS = "f4c7a1e38b02"
    PROMOTED = ("public_profile", "public_views")
    STORED   = ("public_views",)
    SEED     = {
        890_001: {"public_views": "false", "public_balances": "false"},
        890_002: {"public_views": "true"},
        890_003: {"public_balances": "false"},
    }


class TestPromoteTheWishlistAndBinderSettings(PromotionContract):
    """
    Revision `c3a7e91d4f28`, the wishlist's setting and the binder's.

    Both are existing members, so either may arrive holding a
    player's choice. The move to their own pages is a `SettingSpec`
    edit and reaches no row, so there is nothing here about it.
    """

    PREVIOUS = "b1f6d3e82a47"
    PROMOTED = ("public_wishlist", "public_binder")
    STORED   = PROMOTED
    SEED     = {
        891_001: {"public_binder": "false", "public_balances": "false"},
        891_002: {"public_wishlist": "false", "public_binder": "true"},
        891_003: {"public_balances": "false"},
    }


class TestPromoteTheAcceptPaymentsSetting(PromotionContract):
    """
    Revision `d5b82c6a1e39`, the payments page's second setting.

    An existing member whose stored value is the one the proposal put
    on the wrong side of the split: a player who had turned payments
    off reads as accepting them again if the copy-out is skipped.
    """

    PREVIOUS = "c3a7e91d4f28"
    PROMOTED = ("accept_payments",)
    STORED   = PROMOTED
    SEED     = {
        892_001: {"accept_payments": "false", "public_balances": "false"},
        892_002: {"accept_payments": "true"},
        892_003: {"public_balances": "false"},
    }


class TestAddTheConfirmGradingColumn(PromotionContract):
    """
    Revision `e7c14fa93b52`, the grading page's one setting.

    The member arrives with this release, so the column is the whole
    revision and no row holds a value to move.
    """

    PREVIOUS = "d5b82c6a1e39"
    PROMOTED = ("confirm_grading",)
    STORED   = ()
    SEED     = {
        893_001: {"public_balances": "false"},
        893_002: {},
    }

    @pytest.mark.skip(reason="a new member has no stored value to move")
    def test_a_stored_value_lands_in_its_column(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        pass


class TestAddTheAchievementNotificationsColumn(PromotionContract):
    """
    Revision `b4d93a1e7c52`, the achievements page's one setting.

    The first promotion of a choice rather than a toggle, so the
    column is `sa.String` and the stored text is the member's own
    value. The member arrives with this release, so the column is the
    whole revision and no row holds a value to move.
    """

    PREVIOUS = "a2f5c81d3e47"
    PROMOTED = ("achievement_notifications",)
    STORED   = ()
    SEED     = {
        895_001: {"public_balances": "false"},
        895_002: {},
    }

    @pytest.mark.skip(reason="a new member has no stored value to move")
    def test_a_stored_value_lands_in_its_column(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        pass

    def test_a_chosen_target_folds_back_as_its_own_slug(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        """
        A choice goes back into `extras` as the member's value.

        The four promotions before this one encode a boolean as
        `"true"` or `"false"`, and reusing that here would write the
        word `true` under a key the repository reads as a target.
        """
        command.upgrade(config, "head")

        engine = _engine(prepromotion)
        try:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        f"UPDATE {SETTINGS_TABLE}"
                        " SET achievement_notifications = 'channel'"
                        " WHERE player_id = :id",
                    ),
                    {"id": 895_002},
                )
        finally:
            engine.dispose()

        command.downgrade(config, self.PREVIOUS)
        stored = _stored_extras(prepromotion)

        assert stored[895_002] == {"achievement_notifications": "channel"}


class TestPromoteTheDrawSettings(PromotionContract):
    """
    Revision `c6e18b4f2a93`, the draw page's three settings.

    All three are existing members, so any of them may arrive holding
    a choice. A player who had switched one off and did not get the
    copy-out would come back on, because NULL means unset.
    """

    PREVIOUS = "b4d93a1e7c52"
    PROMOTED = ("draw_images", "draw_broadcast", "draw_reveals")
    STORED   = PROMOTED
    SEED     = {
        896_001: {"draw_images": "false", "public_balances": "false"},
        896_002: {"draw_broadcast": "false", "draw_reveals": "true"},
        896_003: {"public_balances": "true"},
    }


class TestAddTheGradingNotificationsColumn(PromotionContract):
    """
    Revision `f1a4c8e26b73`, the grading page's second setting.

    The member arrives with this release, so no row holds a value to
    move. The revision's other half is on `grading_submissions` and is
    covered by `TestStampExistingSubmissions`.
    """

    PREVIOUS = "d7f26a9c4b81"
    PROMOTED = ("grading_notifications",)
    STORED   = ()
    SEED     = {
        897_001: {"public_balances": "false"},
        897_002: {},
    }

    @pytest.mark.skip(reason="a new member has no stored value to move")
    def test_a_stored_value_lands_in_its_column(
        self,
        prepromotion: Path,
        config:       Config,
    ) -> None:
        pass


# ── A Database From Before The Level-Up Target ────────────────────────────────

# `a2f5c81d3e47` converts a column rather than adding one, so
# `PromotionContract` does not fit: its cases assume a column that was
# not there before and a boolean encoding. This follows
# `TestCollapseSettingsToOneRow` instead.

# The table as `e7c14fa93b52` leaves it, with `level_up_messages`
# still a `Boolean`. Written out rather than reflected, because the
# point of the fixture is a shape the models no longer describe.
PRECONVERSION_SETTINGS = """
CREATE TABLE player_settings (
    player_id BIGINT NOT NULL,
    account_timezone VARCHAR,
    level_up_messages BOOLEAN,
    payment_receipts BOOLEAN,
    extras JSON NOT NULL,
    created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,
    updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,
    public_profile BOOLEAN,
    public_views BOOLEAN,
    public_wishlist BOOLEAN,
    public_binder BOOLEAN,
    accept_payments BOOLEAN,
    confirm_grading BOOLEAN,
    PRIMARY KEY (player_id),
    FOREIGN KEY(player_id) REFERENCES players (id) ON DELETE CASCADE
)
"""

# One row per answer the conversion owes: off, on, never chosen, and
# a row carrying the other columns the rebuild must not drop.
PRECONVERSION_ROWS = (
    (894_001, 0,    None,                  {}),
    (894_002, 1,    None,                  {}),
    (894_003, None, None,                  {"public_balances": "false"}),
    (894_004, 0,    "America/Los_Angeles", {"public_balances": "false"}),
)

# The revision before the conversion, for the downgrade case.
BEFORE_CONVERSION = "e7c14fa93b52"


def _column_type(database: Path, column: str) -> str:
    """The declared type of one `player_settings` column."""
    engine = _engine(database)

    try:
        held = {
            found["name"]: str(found["type"])
            for found in inspect(engine).get_columns(SETTINGS_TABLE)
        }
    finally:
        engine.dispose()

    return held[column]


def _converted(database: Path) -> dict[int, dict]:
    """Each player's row after the conversion, mapped by player ID."""
    engine = _engine(database)

    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT player_id, level_up_messages, account_timezone,"
                    f" confirm_grading, extras FROM {SETTINGS_TABLE}",
                ),
            ).all()
    finally:
        engine.dispose()

    return {
        row[0]: dict(
            level_up_messages = row[1],
            account_timezone  = row[2],
            confirm_grading   = row[3],
            extras            = json.loads(row[4] or "{}"),
        )
        for row in rows
    }


def _build_preconversion(database: Path) -> None:
    """Build the settings table holding `level_up_messages` as a boolean."""
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE {SETTINGS_TABLE}"))
        conn.execute(text(PRECONVERSION_SETTINGS))

        for player_id, held, zone, extras in PRECONVERSION_ROWS:
            conn.execute(
                text("INSERT INTO players (id) VALUES (:id)"),
                {"id": player_id},
            )
            conn.execute(
                text(
                    f"INSERT INTO {SETTINGS_TABLE}"
                    " (player_id, level_up_messages, account_timezone,"
                    " confirm_grading, extras)"
                    " VALUES (:player, :held, :zone, 1, :extras)",
                ),
                {
                    "player": player_id,
                    "held":   held,
                    "zone":   zone,
                    "extras": json.dumps(extras),
                },
            )

    engine.dispose()


@pytest.fixture
def preconversion(
    database:   Path,
    config:     Config,
    make_state: StateMaker,
) -> Path:
    """
    A database holding `level_up_messages` as a boolean column.

    Built from the current models, then `player_settings` is replaced
    with the shape it had before `a2f5c81d3e47` and filled from
    `PRECONVERSION_ROWS`. Stamped at the revision that shape belongs
    to, so `alembic upgrade head` runs the conversion and nothing
    else.

    The stamp is left out of the prebuilt state, because writing it
    needs a config bound to the file it stamps and costs two
    statements against the copy.
    """
    make_state("preconversion", _build_preconversion, database)
    command.stamp(config, BEFORE_CONVERSION)
    return database


class TestConvertLevelUpMessagesToATarget:
    """
    `alembic upgrade head` against a database holding the boolean.

    Revision `a2f5c81d3e47` rebuilds the table to change one column's
    type, which is the operation that loses a column whenever
    `copy_from` names fewer than the table has. Both halves are
    watched here: the values the conversion maps, and everything it
    has to leave alone.
    """

    def test_the_fixture_reproduces_the_old_shape(
        self,
        preconversion: Path,
    ) -> None:
        """
        The starting point really is the boolean column.

        Without this every case below could run against a table that
        was already converted and prove nothing.
        """
        assert _column_type(preconversion, "level_up_messages") == "BOOLEAN"

    def test_upgrade_leaves_no_drift(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        command.upgrade(config, "head")

        assert not _drift(preconversion)

    def test_the_column_holds_text_afterwards(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        command.upgrade(config, "head")

        assert _column_type(preconversion, "level_up_messages") == "VARCHAR"

    def test_every_boolean_becomes_the_target_it_stood_for(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        command.upgrade(config, "head")
        converted = _converted(preconversion)

        assert converted[894_001]["level_up_messages"] == "off"
        assert converted[894_002]["level_up_messages"] == "channel"

    def test_a_player_who_never_chose_stays_unset(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        # NULL is what keeps the retuned default, which this release
        # moves to `channel`, reaching a player who never chose.
        command.upgrade(config, "head")
        converted = _converted(preconversion)

        assert converted[894_003]["level_up_messages"] is None

    def test_the_column_holds_nothing_but_a_target_or_null(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        command.upgrade(config, "head")
        held = {
            row["level_up_messages"]
            for row in _converted(preconversion).values()
        }

        assert held <= {None, "off", "channel", "dm"}

    def test_the_rebuild_keeps_every_other_column(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        """
        A `copy_from` naming fewer columns than the table has rebuilds
        it without them, and the data in them is gone.
        """
        command.upgrade(config, "head")
        columns = _columns(preconversion, SETTINGS_TABLE)

        assert {
            "account_timezone",
            "payment_receipts",
            "public_profile",
            "public_views",
            "public_wishlist",
            "public_binder",
            "accept_payments",
            "confirm_grading",
            "extras",
        } <= columns

    def test_the_rebuild_keeps_every_other_value(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        command.upgrade(config, "head")
        row = _converted(preconversion)[894_004]

        assert row["account_timezone"] == "America/Los_Angeles"
        assert row["confirm_grading"] == 1
        assert row["extras"] == {"public_balances": "false"}

    def test_the_rebuilt_table_keeps_its_cascade(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        """
        Deleting the player still takes their settings with them.

        Reflecting SQLite's DDL loses `ON DELETE CASCADE`, which is
        why `copy_from` writes the constraint out rather than leaving
        batch mode to find it.
        """
        command.upgrade(config, "head")

        engine = _engine(preconversion)
        try:
            with engine.begin() as conn:
                conn.execute(text("PRAGMA foreign_keys = ON"))
                conn.execute(
                    text("DELETE FROM players WHERE id = :id"),
                    {"id": 894_001},
                )
        finally:
            engine.dispose()

        assert 894_001 not in _converted(preconversion)

    def test_downgrade_puts_the_boolean_back(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        """
        `off` comes back false and `channel` comes back true.

        A downgrade that only changed the type back would leave the
        text sitting in a boolean column, where it reads as true
        whichever target it named.
        """
        command.upgrade(config, "head")
        command.downgrade(config, BEFORE_CONVERSION)
        converted = _converted(preconversion)

        assert _column_type(preconversion, "level_up_messages") == "BOOLEAN"
        assert converted[894_001]["level_up_messages"] == 0
        assert converted[894_002]["level_up_messages"] == 1
        assert converted[894_003]["level_up_messages"] is None

    def test_downgrade_folds_a_dm_into_the_boolean(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        """
        A player who chose DM comes back as simply wanting one.

        The lossy half, pinned because a boolean has no room for a
        third answer. What matters is that the choice survives as
        true: a mapping that recognised only `channel` would write
        NULL and revert the player to the default.
        """
        command.upgrade(config, "head")

        engine = _engine(preconversion)
        try:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        f"UPDATE {SETTINGS_TABLE}"
                        " SET level_up_messages = 'dm'"
                        " WHERE player_id = :id",
                    ),
                    {"id": 894_002},
                )
        finally:
            engine.dispose()

        command.downgrade(config, BEFORE_CONVERSION)
        converted = _converted(preconversion)

        assert converted[894_002]["level_up_messages"] == 1

    def test_upgrade_on_an_already_current_database_is_a_no_op(
        self,
        preconversion: Path,
        config:        Config,
    ) -> None:
        command.upgrade(config, "head")
        before = _converted(preconversion)
        command.upgrade(config, "head")

        assert _converted(preconversion) == before
        assert not _drift(preconversion)


# ── A Database From Before The Achievement Counters ───────────────────────────

STATS_TABLE = "player_stats"

# The draws the backfill has to read, as `(player, rarity)`. Rarity
# lives on the card rather than on the log entry, which is why the
# revision joins `cards` at all, so the fixture builds a card per
# rarity and points the entries at it.
#
# The counts owed: two commons and one uncommon for player 1, one rare
# for player 2, and nothing for player 3, who has no row in `players`.
PRESTATS_DRAWS = (
    (1, CardRarity.TCG_COMMON),
    (1, CardRarity.TCG_COMMON),
    (1, CardRarity.PKT_UNCOMMON),
    (2, CardRarity.TCG_RARE),
    (3, CardRarity.TCG_COMMON),
)


def _build_prestats(database: Path) -> None:
    """Build the shape `player_stats` is missing from, with draws logged."""
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE {STATS_TABLE}"))

    with Session(engine) as db:
        series = build_series()
        db.add(series)
        db.flush()

        expansion = build_expansion(series.id)
        db.add(expansion)
        db.flush()

        set_ = build_set(expansion.id)
        db.add(set_)
        db.flush()

        cards = {}
        for _, rarity in PRESTATS_DRAWS:
            if rarity not in cards:
                cards[rarity] = build_card(set_.id, rarity=rarity)
                db.add(cards[rarity])
        db.flush()

        for player_id in (1, 2):
            db.add(Player(id=player_id))
        db.flush()

        for player_id, rarity in PRESTATS_DRAWS:
            card = cards[rarity]
            db.add(DrawHistory(
                player_id = player_id,
                print_id  = card.id,
                card_id   = card.id,
                copy_id   = uuid.uuid4(),
                pool_id   = "drawpool",
            ))
        db.commit()

    engine.dispose()


@pytest.fixture
def prestats(database: Path, make_state: StateMaker) -> Path:
    """
    A database with a draw log and no counters.

    Built from the current models and then cut back: `player_stats` is
    dropped, leaving what a database created before the counters landed
    looks like. Two registered players carry draws, and a third set of
    draws names a player ID with no row in `players`. `draw_history`
    has no foreign key, so that is a real state and the one the
    backfill's `IN (SELECT id FROM players)` clause exists for.

    Synchronous, like every test in this module: the content chain goes
    in through the factories on a plain `Session`, because the async
    `session` fixture cannot reach a file the Alembic env will migrate.
    """
    return make_state("prestats", _build_prestats, database)


def _stats(database: Path) -> dict[tuple[int, str], int]:
    """Every counter row, keyed by `(player_id, stat)`."""
    engine = _engine(database)
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(f"SELECT player_id, stat, value FROM {STATS_TABLE}"),
            ).all()
    finally:
        engine.dispose()

    return {(player_id, stat): value for player_id, stat, value in rows}


class TestUpgradeAddsTheAchievementCounters:
    """
    `alembic upgrade head` against a database missing `player_stats`.

    The one case revision `b7e4c9a21f58` exists for, and the only test
    that reaches its backfill: `TestUpgradeOnEmptyDatabase` exercises
    the guard that makes the revision step aside, so without this
    neither the `create_table` nor the four `INSERT ... SELECT`s would
    ever run.
    """

    def test_the_fixture_reproduces_the_gap(self, prestats: Path) -> None:
        engine = _engine(prestats)
        try:
            assert STATS_TABLE not in inspect(engine).get_table_names()
        finally:
            engine.dispose()

    def test_upgrade_creates_the_table(
        self,
        prestats: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")

        engine = _engine(prestats)
        try:
            assert STATS_TABLE in inspect(engine).get_table_names()
        finally:
            engine.dispose()

        assert not _drift(prestats)

    def test_the_backfill_counts_every_draw(
        self,
        prestats: Path,
        config:   Config,
    ) -> None:
        """
        A veteran's ladder starts where their history left it.

        Starting every counter at zero is the failure this backfill
        exists to avoid, and nothing else in the suite would notice: a
        zero reads as an ordinary row for a player who has not drawn.
        """
        command.upgrade(config, "head")

        stats = _stats(prestats)

        assert stats[1, "draws_total"] == 3
        assert stats[2, "draws_total"] == 1

    def test_the_backfill_counts_each_rarity_into_its_bucket(
        self,
        prestats: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")

        stats = _stats(prestats)

        assert stats[1, "draws_common"]   == 2
        assert stats[1, "draws_uncommon"] == 1
        assert stats[2, "draws_rare"]     == 1

    def test_a_counter_the_player_never_moved_gets_no_row(
        self,
        prestats: Path,
        config:   Config,
    ) -> None:
        # A missing row is the zero value, so the backfill writes no row
        # for a bucket a player has never drawn into.
        command.upgrade(config, "head")

        stats = _stats(prestats)

        assert (1, "draws_rare") not in stats
        assert (2, "draws_common") not in stats

    def test_draws_by_a_deleted_player_are_left_out(
        self,
        prestats: Path,
        config:   Config,
    ) -> None:
        # `draw_history` has no foreign key to `players`, so a hard
        # deleted player's entries survive them. `player_stats` does
        # have one, and would reject a row for an ID with no account.
        command.upgrade(config, "head")

        stats = _stats(prestats)

        assert not [key for key in stats if key[0] == 3]

    def test_upgrade_on_an_already_current_database_is_a_no_op(
        self,
        prestats: Path,
        config:   Config,
    ) -> None:
        # A second run must not double every counter, which is what an
        # unguarded backfill would do.
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        assert _stats(prestats)[1, "draws_total"] == 3
        assert not _drift(prestats)

    def test_downgrade_then_upgrade_backfills_again(
        self,
        prestats: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")
        command.downgrade(config, "a3f6b1d87e24")

        engine = _engine(prestats)
        try:
            assert STATS_TABLE not in inspect(engine).get_table_names()
        finally:
            engine.dispose()

        command.upgrade(config, "head")

        assert _stats(prestats)[1, "draws_total"] == 3
        assert not _drift(prestats)

# ── A Database From Before The Grading Stamp ──────────────────────────────────

# The other half of `f1a4c8e26b73`. `PromotionContract` covers the
# settings column; this covers the stamp on `grading_submissions`,
# which is not a promotion and has a backfill of its own.

SUBMISSIONS_TABLE = "grading_submissions"
NOTIFIED_COLUMN   = "notified_at"
NOTIFIED_INDEX    = "ix_grading_status_notified"


def _naive(moment: datetime, /) -> str:
    """
    One moment as the text `UTCDateTime` would have written.

    A bind on a raw statement carries no type, so writing a `datetime`
    would go through the driver's deprecated adapter rather than
    through the column.
    """
    return moment.replace(tzinfo=None).isoformat(sep=" ")


def _submissions(database: Path) -> dict[int, datetime | None]:
    """Each submission's `notified_at`, mapped by ID."""
    engine = _engine(database)

    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"SELECT id, {NOTIFIED_COLUMN}"
                    f" FROM {SUBMISSIONS_TABLE}",
                ),
            ).all()
        return {row[0]: row[1] for row in rows}
    finally:
        engine.dispose()


def _build_prestamp(database: Path) -> None:
    """Build the shape the stamp column and its index are missing from."""
    engine = _engine(database)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(
            text(
                f"DROP INDEX {NOTIFIED_INDEX}",
            ),
        )
        conn.execute(
            text(
                f"ALTER TABLE {SUBMISSIONS_TABLE}"
                f" DROP COLUMN {NOTIFIED_COLUMN}",
            ),
        )

    engine.dispose()


class TestStampExistingSubmissions:
    """
    Revision `f1a4c8e26b73`, the half on `grading_submissions`.

    The backfill is what keeps the first sweep after an upgrade from
    DMing every player about every card already sitting ready, and
    from skipping the ones still at the grader.
    """

    FINISHED = 1
    RUNNING  = 2

    @pytest.fixture
    def prestamp(self, database: Path, make_state: StateMaker) -> Path:
        """
        A database at the shape before the stamp, holding two rows.

        Built from the current models and then cut back down, the way
        the `legacy` fixture is. One submission finished an hour ago
        and one finishes in an hour; foreign keys are off on a bare
        SQLite connection, so neither needs a copy to name.

        The two rows are written per test rather than prebuilt, because
        both are placed relative to the clock and a row an hour ahead
        of a prebuilt state is not an hour ahead of the test reading
        it.
        """
        make_state("prestamp", _build_prestamp, database)

        engine = _engine(database)

        now  = datetime.now(UTC)
        sent = _naive(now - timedelta(hours=2))

        with engine.begin() as conn:
            for row_id, finishes in (
                (self.FINISHED, _naive(now - timedelta(hours=1))),
                (self.RUNNING,  _naive(now + timedelta(hours=1))),
            ):
                conn.execute(
                    text(
                        f"INSERT INTO {SUBMISSIONS_TABLE}"
                        " (id, player_id, copy_id, print_id, status,"
                        " currency, cost, submitted_at, finishes_at)"
                        " VALUES (:id, 898001, :copy, 'p-1', 'submitted',"
                        " 'coin', 500, :sent, :finishes)",
                    ),
                    {
                        "id":       row_id,
                        "copy":     uuid.uuid4().hex,
                        "sent":     sent,
                        "finishes": finishes,
                    },
                )

        engine.dispose()
        return database

    def test_the_fixture_reproduces_the_old_shape(
        self,
        prestamp: Path,
    ) -> None:
        columns = _columns(prestamp, SUBMISSIONS_TABLE)

        assert NOTIFIED_COLUMN not in columns
        assert NOTIFIED_INDEX not in _indexes(prestamp, SUBMISSIONS_TABLE)

    def test_upgrade_leaves_no_drift(
        self,
        prestamp: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")

        assert not _drift(prestamp)

    def test_upgrade_adds_the_index_the_sweep_reads_through(
        self,
        prestamp: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")

        assert NOTIFIED_INDEX in _indexes(prestamp, SUBMISSIONS_TABLE)

    def test_a_finished_submission_is_stamped(
        self,
        prestamp: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")

        assert _submissions(prestamp)[self.FINISHED] is not None

    def test_a_running_submission_is_left_to_be_announced(
        self,
        prestamp: Path,
        config:   Config,
    ) -> None:
        """
        A wait that ends after the upgrade still earns its message.

        Stamping every row regardless would be simpler and would make
        the cards in flight at deploy time the one batch nobody is
        ever told about.
        """
        command.upgrade(config, "head")

        assert _submissions(prestamp)[self.RUNNING] is None

    def test_running_it_twice_changes_nothing(
        self,
        prestamp: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        assert _submissions(prestamp)[self.RUNNING] is None
        assert not _drift(prestamp)

    def test_downgrade_then_upgrade_stamps_again(
        self,
        prestamp: Path,
        config:   Config,
    ) -> None:
        command.upgrade(config, "head")
        command.downgrade(config, "d7f26a9c4b81")

        assert NOTIFIED_COLUMN not in _columns(prestamp, SUBMISSIONS_TABLE)

        command.upgrade(config, "head")

        assert _submissions(prestamp)[self.FINISHED] is not None
        assert not _drift(prestamp)
