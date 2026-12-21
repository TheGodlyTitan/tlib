"""restore on delete clauses on content foreign keys

Rebuilds the five content tables whose foreign keys reached the database
without the ``ON DELETE`` action their models declare.

Same cause as the revision before this one: these tables were created by
`Base.metadata.create_all` before the actions were added to the models,
and `create_all` never alters a table that already exists. Unlike a
missing column this drift is silent — SQLite happily accepts a foreign
key with no action and simply does nothing on delete, so the RESTRICT
guards the repositories document (`CardSeries.expansions`,
`Card.set_id`, and the rest) were inert, and `copies` was not being
cleaned up when a player row went away.

A foreign key's action cannot be altered in place under SQLite; the
table has to be rebuilt and its rows copied. Alembic's batch mode does
that — `_alembic_tmp_<table>`, copy, drop, rename — and `copy_from` tells
it what to build. Note that foreign key enforcement is *off* inside a
migration (the engine `env.py` builds has no `PRAGMA foreign_keys`
listener, unlike the one `Database.start()` builds), which is what makes
dropping a referenced table safe here and why the rebuild order below
does not matter.

`copy_from` is taken from the live models rather than transcribed as a
frozen literal, deliberately. The goal of this revision is precisely
"make these tables match the models", the project already treats
`Base.metadata` as the shape of record (`Database.create_all`), and
hand-copying sixty-odd columns and their constraints risks silently
dropping a CHECK or a UNIQUE on tables that hold real rows. The cost is
that this revision is not frozen in time: re-running it years from now
reproduces the models as they are then, not as they are today.

Revision ID: 3bc3f4270204
Revises: b8d37670e454
Create Date: 2026-09-26 23:40:08.427545

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3bc3f4270204'
down_revision: Union[str, Sequence[str], None] = 'b8d37670e454'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

# Table -> constrained column -> the action its model declares. Only the
# foreign keys that actually reached the database bare are listed; the
# ones that came through intact (`copies.card_id`, `copies.print_id`,
# `print_sequence.print_id`) are left alone, so a downgrade puts back
# exactly what was there before rather than stripping those too.
BARE_FOREIGN_KEYS: dict[str, dict[str, str]] = {
    "series":     {},
    "expansions": {"series_id":    "RESTRICT"},
    "sets":       {"expansion_id": "RESTRICT"},
    "cards":      {"set_id":       "RESTRICT"},
    "prints":     {"card_id":      "RESTRICT"},
    "copies":     {"player_id":    "CASCADE"},
}

# `series` owns no foreign keys, so it is not rebuilt — it is listed
# above only to keep the content chain readable. Anything with an empty
# mapping is skipped.
REBUILD_TABLES = tuple(
    table for table, columns in BARE_FOREIGN_KEYS.items() if columns
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _model_table(name: str) -> sa.Table:
    """
    A standalone copy of the model's table definition.

    Detached into its own `MetaData` so batch mode cannot reach the real
    `Base.metadata` that the running application shares.
    """
    from database.models import Base

    return Base.metadata.tables[name].to_metadata(sa.MetaData())


def _without_actions(name: str) -> sa.Table:
    """
    The model's table with this revision's `ON DELETE` actions removed —
    the shape the table had before the upgrade.
    """
    table = _model_table(name)
    targets = BARE_FOREIGN_KEYS[name]

    for constraint in table.foreign_key_constraints:
        columns = {column.name for column in constraint.columns}
        if columns & targets.keys():
            constraint.ondelete = None

    return table


def _actions(table: str) -> dict[str, str | None]:
    """
    The `ON DELETE` action the live database currently has per
    constrained column, for the columns this revision targets.
    """
    inspector = sa.inspect(op.get_bind())

    live: dict[str, str | None] = {}
    for key in inspector.get_foreign_keys(table):
        action = (key.get("options") or {}).get("ondelete")
        for column in key["constrained_columns"]:
            live[column] = action

    return {
        column: live.get(column)
        for column in BARE_FOREIGN_KEYS[table]
    }


def _rebuild(table: str, definition: sa.Table) -> None:
    """
    Rebuild `table` as `definition`, carrying its rows across.
    """
    with op.batch_alter_table(
        table,
        copy_from = definition,
        recreate  = "always",
        schema    = None,
    ):
        # No directives: `copy_from` is already the shape we want, and
        # batch mode builds the replacement table from it.
        pass

    _restore_indexes(table, definition)


def _restore_indexes(table: str, definition: sa.Table) -> None:
    """
    Put back any index the rebuild did not carry over.

    Batch mode skips indexes that came from `Column(index=True)` rather
    than an explicit `Index(...)` — see `_column_flag` in alembic's
    `batch.py`. That silently costs `copies` both `ix_copies_grade` and
    `ix_copies_originator_id`, which are declared exactly that way.

    Issuing the definition's own `Index` objects rather than rebuilding
    them from column names keeps whatever they were declared with —
    uniqueness, ordering, expressions.
    """
    bind      = op.get_bind()
    inspector = sa.inspect(bind)
    live      = {index["name"] for index in inspector.get_indexes(table)}

    for index in sorted(definition.indexes, key=lambda index: index.name or ""):
        if index.name not in live:
            bind.execute(sa.schema.CreateIndex(index))


def _needs(table: str, wanted: dict[str, str | None]) -> bool:
    """
    Whether `table` exists and differs from `wanted`.

    Migrations run before `create_all` at startup, so on a fresh install
    none of these tables exist yet and every step here is a no-op.
    Skipping a table that already agrees keeps the revision cheap to
    re-run and avoids rewriting thousands of rows for nothing.
    """
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(table):
        return False
    return _actions(table) != wanted


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Rebuild the content tables with the actions their models declare."""
    for table in REBUILD_TABLES:
        wanted = dict(BARE_FOREIGN_KEYS[table])
        if _needs(table, wanted):
            _rebuild(table, _model_table(table))


def downgrade() -> None:
    """Rebuild the content tables with those actions stripped again."""
    for table in reversed(REBUILD_TABLES):
        wanted = dict.fromkeys(BARE_FOREIGN_KEYS[table], None)
        if _needs(table, wanted):
            _rebuild(table, _without_actions(table))
