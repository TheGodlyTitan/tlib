from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from database.errors import SchemaDriftError
from database.schema import compare_schema
from database.models import Base

from .helpers import (
    BARE_DELETE_ACTIONS,
    bare_action_metadata,
)

if TYPE_CHECKING:
    from typing import AsyncGenerator
    from database.types import AsyncEngine


# The bug these tests stand against: `deleted_at` was added to the
# content models by SoftDeleteMixin long after the database had been
# built, and `create_all` never alters a table that already exists. The
# column therefore never reached `series`, `expansions`, `sets`, `cards`
# or `prints`, and startup died on the first read of any of them with a
# bare `no such column: series.deleted_at` — from inside the content
# sync, three layers away from the actual cause.
#
# No test built on `create_all` alone can catch that: create_all and the
# models come from the same metadata, so they can never disagree. What
# can be caught is the drift itself, which is what `compare_schema`
# reports and what these tests pin down.


async def _drift(engine: AsyncEngine):
    """Run `compare_schema` against an async engine."""
    async with engine.connect() as conn:
        return await conn.run_sync(compare_schema)


@pytest_asyncio.fixture
async def engine() -> AsyncGenerator[AsyncEngine, None]:
    """
    An engine this module owns, with the schema rebuilt per test.

    Shadows the session-scoped `engine` in `tests/conftest.py`, which
    these tests cannot use. Drift is built here by running the DDL that
    caused it, and a dropped column or table is not something the root
    fixture's per-test rollback puts back: that rollback belongs to the
    `session` fixture's transaction, and these tests never open one. A
    schema this module destroys has to be a schema it owns.

    Function-scoped on the same grounds. Nine of the tests below leave
    the schema broken on purpose.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


# ── Agreement ─────────────────────────────────────────────────────────────────

class TestSchemaAgrees:
    """
    `compare_schema` on a database built straight from the models.
    """

    async def test_reports_no_drift(self, engine: AsyncEngine) -> None:
        """
        A freshly created schema matches the models it was built from.
        """
        assert not await _drift(engine)

    async def test_drift_is_empty(self, engine: AsyncEngine) -> None:
        """
        Nothing is reported missing, in any category.
        """
        drift = await _drift(engine)

        assert drift.missing_tables       == ()
        assert drift.missing_columns      == ()
        assert drift.wrong_delete_actions == ()

    async def test_raise_if_drifted_is_silent(self, engine: AsyncEngine) -> None:
        """
        The guard startup calls lets an agreeing schema through.
        """
        (await _drift(engine)).raise_if_drifted()


# ── Missing Columns ───────────────────────────────────────────────────────────

class TestMissingColumn:
    """
    `compare_schema` on a table that exists but lacks a model column.

    Each case drops a column from the live schema, which is exactly the
    shape a database left behind by an unmigrated mixin has.
    """

    @pytest.mark.parametrize(
        "table",
        ["series", "expansions", "sets", "cards", "prints"],
    )
    async def test_soft_delete_column_is_reported(
        self,
        engine: AsyncEngine,
        table:  str,
    ) -> None:
        """
        A content table missing `deleted_at` is named, per table.

        Parametrised over all five tables the mixin covers: the original
        failure named only `series`, but every one of them had drifted,
        and a check that noticed just the first would have let the next
        four through.
        """
        async with engine.begin() as conn:
            await conn.execute(text(f"ALTER TABLE {table} DROP COLUMN deleted_at"))

        drift = await _drift(engine)

        assert drift.missing_columns == ((table, "deleted_at"),)
        assert drift.missing_tables  == ()
        assert drift

    async def test_every_drifted_column_is_reported(self, engine: AsyncEngine) -> None:
        """
        All missing columns are collected, not just the first found.

        A one-at-a-time report would send someone round the startup loop
        five times to learn what a single run could have told them.
        """
        async with engine.begin() as conn:
            for table in ("series", "expansions", "sets", "cards", "prints"):
                await conn.execute(text(f"ALTER TABLE {table} DROP COLUMN deleted_at"))
            await conn.execute(text("ALTER TABLE print_sequence DROP COLUMN created_at"))

        drift = await _drift(engine)

        assert drift.missing_columns == (
            ("cards",          "deleted_at"),
            ("expansions",     "deleted_at"),
            ("print_sequence", "created_at"),
            ("prints",         "deleted_at"),
            ("series",         "deleted_at"),
            ("sets",           "deleted_at"),
        )

    async def test_raises_schema_drift_error(self, engine: AsyncEngine) -> None:
        """
        The guard startup calls raises, naming table and column.

        The point of the check is that the message says where to look —
        the failure it replaces did not.
        """
        async with engine.begin() as conn:
            await conn.execute(text("ALTER TABLE series DROP COLUMN deleted_at"))

        drift = await _drift(engine)

        with pytest.raises(SchemaDriftError) as caught:
            drift.raise_if_drifted()

        assert caught.value.missing_columns == (("series", "deleted_at"),)
        assert "series.deleted_at" in str(caught.value)


# ── Missing Tables ────────────────────────────────────────────────────────────

class TestMissingTable:
    """
    `compare_schema` on a model with no table at all.
    """

    async def test_table_is_reported(self, engine: AsyncEngine) -> None:
        """
        A dropped table is named as missing.
        """
        async with engine.begin() as conn:
            await conn.execute(text("DROP TABLE print_sequence"))

        drift = await _drift(engine)

        assert drift.missing_tables == ("print_sequence",)

    async def test_columns_of_a_missing_table_are_not_listed(
        self,
        engine: AsyncEngine,
    ) -> None:
        """
        A missing table's columns stay out of `missing_columns`.

        Listing them would bury the one fact that matters — the table
        isn't there — under a column for every field on the model.
        """
        async with engine.begin() as conn:
            await conn.execute(text("DROP TABLE print_sequence"))

        drift = await _drift(engine)

        assert all(table != "print_sequence" for table, _ in drift.missing_columns)


# ── Direction ─────────────────────────────────────────────────────────────────

class TestExtraColumnsIgnored:
    """
    Drift is only reported in the direction that breaks queries.
    """

    async def test_column_absent_from_the_models_is_not_drift(
        self,
        engine: AsyncEngine,
    ) -> None:
        """
        A column the database has and the models don't is left alone.

        Nothing selects it, so failing on it would block startup over a
        leftover from an old revision.
        """
        async with engine.begin() as conn:
            await conn.execute(text("ALTER TABLE series ADD COLUMN legacy_flag INTEGER"))

        assert not await _drift(engine)

    async def test_table_absent_from_the_models_is_not_drift(
        self,
        engine: AsyncEngine,
    ) -> None:
        """
        A table the database has and the models don't is left alone —
        `alembic_version` is one, on every real database.
        """
        async with engine.begin() as conn:
            await conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR)"))

        assert not await _drift(engine)


# ── Delete Actions ────────────────────────────────────────────────────────────
#
# The second half of the same drift: `create_all` left five foreign keys
# without the `ON DELETE` action their models declare. Unlike a missing
# column this one never raises — SQL falls back to NO ACTION, which still
# blocks a parent delete, so the RESTRICT cases behaved correctly by
# accident. `copies.player_id` did not: its CASCADE never arrived, so
# deleting a player failed instead of taking their copies with it.

DECLARED_ACTIONS = BARE_DELETE_ACTIONS


@pytest_asyncio.fixture
async def bare(request) -> AsyncGenerator[AsyncEngine, None]:
    """
    An engine whose schema was built with some delete actions stripped.

    Parametrised with the `(table, column)` pairs to strip; defaults to
    every pair in `DECLARED_ACTIONS`.
    """
    targets = getattr(request, "param", tuple(DECLARED_ACTIONS))

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(bare_action_metadata(*targets).create_all)
    yield engine
    await engine.dispose()


class TestWrongDeleteActions:
    """
    `compare_schema` on foreign keys built without their declared action.
    """

    @pytest.mark.parametrize(
        ("bare", "expected"),
        [((pair,), (pair, action)) for pair, action in DECLARED_ACTIONS.items()],
        indirect=["bare"],
    )
    async def test_a_stripped_action_is_reported(
        self,
        bare:     AsyncEngine,
        expected: tuple[tuple[str, str], str],
    ) -> None:
        """
        Each foreign key missing its action is named, with both the
        declared action and what the database actually has.
        """
        (table, column), action = expected

        drift = await _drift(bare)

        assert drift.wrong_delete_actions == ((table, column, action, None),)
        assert drift.missing_tables  == ()
        assert drift.missing_columns == ()
        assert drift

    async def test_every_stripped_action_is_reported(self, bare: AsyncEngine) -> None:
        """
        All five are collected in one pass.
        """
        drift = await _drift(bare)

        assert drift.wrong_delete_actions == (
            ("cards",      "set_id",       "RESTRICT", None),
            ("copies",     "player_id",    "CASCADE",  None),
            ("expansions", "series_id",    "RESTRICT", None),
            ("prints",     "card_id",      "RESTRICT", None),
            ("sets",       "expansion_id", "RESTRICT", None),
        )

    async def test_raises_schema_drift_error(self, bare: AsyncEngine) -> None:
        """
        The guard startup calls raises, saying what each action should be.
        """
        drift = await _drift(bare)

        with pytest.raises(SchemaDriftError) as caught:
            drift.raise_if_drifted()

        assert len(caught.value.wrong_delete_actions) == len(DECLARED_ACTIONS)
        assert "copies.player_id is NO ACTION, expected CASCADE" in str(caught.value)

    async def test_actions_that_arrived_intact_are_not_reported(
        self,
        bare: AsyncEngine,
    ) -> None:
        """
        Foreign keys that did carry their action through stay quiet.

        `copies.card_id` and `copies.print_id` were never bare, and a
        check that flagged them would send someone rebuilding a table for
        no reason.
        """
        drift = await _drift(bare)
        reported = {(table, column) for table, column, _, _ in drift.wrong_delete_actions}

        assert ("copies", "card_id")  not in reported
        assert ("copies", "print_id") not in reported

    async def test_no_action_is_not_treated_as_a_difference(
        self,
        engine: AsyncEngine,
    ) -> None:
        """
        A model that declares no action is satisfied by a bare key.

        `NO ACTION` and no clause at all are the same thing said two
        ways, and `PokedexNumber.card_id` is declared without one.
        """
        drift = await _drift(engine)
        reported = {table for table, _, _, _ in drift.wrong_delete_actions}

        assert "card_pokedex" not in reported
