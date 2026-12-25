"""backfill soft-delete and timestamp columns

Brings pre-existing databases in line with the models after the
soft-delete mixin was added to the content tables and the timestamp
mixin to `print_sequence`.

These tables were originally created by `Base.metadata.create_all`,
which has no concept of migration history and never alters a table that
already exists. Databases built before the mixins landed were therefore
left without the columns, and every query the repositories emit for
those models selects `deleted_at` — so the first read after startup
failed with `no such column: series.deleted_at`.

Each step is guarded on the current schema, because migrations run
*before* `create_all` at startup: on a brand-new database none of these
tables exist yet, and on an already-correct one the columns are already
there. Both cases are a no-op.

Revision ID: b8d37670e454
Revises:
Create Date: 2026-09-26 23:19:00.209775

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8d37670e454'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

# Tables carrying SoftDeleteMixin whose `deleted_at` predates them.
# `deleted_at` is nullable with no server default, so a plain
# ALTER TABLE ADD COLUMN is enough — no table rebuild, which matters on
# `cards` and `prints` where the row counts are in the thousands.
SOFT_DELETE_TABLES = (
    "series",
    "expansions",
    "sets",
    "cards",
    "prints",
)

# `print_sequence` is the odd one out: its two timestamp columns are
# NOT NULL with a CURRENT_TIMESTAMP server default, and SQLite refuses
# ADD COLUMN for any non-constant default. That one needs the table
# rebuilt, so its pre-migration shape is frozen below for batch mode to
# copy from.
PRINT_SEQUENCE_BEFORE = sa.Table(
    "print_sequence",
    sa.MetaData(),
    sa.Column("print_id", sa.String, nullable=False),
    sa.Column("last_sequence", sa.BigInteger, nullable=False),
    sa.PrimaryKeyConstraint("print_id"),
    sa.CheckConstraint(
        "last_sequence >= 0",
        name="ck_print_sequence_non_negative",
    ),
    sa.ForeignKeyConstraint(
        ["print_id"], ["prints.id"],
        ondelete="RESTRICT",
    ),
)

TIMESTAMP_COLUMNS = ("created_at", "updated_at")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _columns(table: str) -> set[str] | None:
    """
    Return the column names of `table`, or None if it doesn't exist.

    Reflected fresh on every call: batch mode rebuilds tables, so a
    cached inspector would go stale mid-migration.
    """
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(table):
        return None
    return {column["name"] for column in inspector.get_columns(table)}


def _soft_delete_column() -> sa.Column:
    """A fresh `deleted_at` column matching SoftDeleteMixin."""
    return sa.Column(
        "deleted_at",
        sa.DateTime(timezone=True),
        nullable=True,
    )


def _timestamp_column(name: str) -> sa.Column:
    """A fresh timestamp column matching TimestampMixin."""
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.text("(CURRENT_TIMESTAMP)"),
        nullable=False,
    )


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Add the columns the models expect, where they are missing."""
    for table in SOFT_DELETE_TABLES:
        columns = _columns(table)
        if columns is None or "deleted_at" in columns:
            continue
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(_soft_delete_column())

    columns = _columns("print_sequence")
    if columns is not None and not set(TIMESTAMP_COLUMNS) <= columns:
        # recreate="always": see PRINT_SEQUENCE_BEFORE above.
        with op.batch_alter_table(
            "print_sequence",
            copy_from = PRINT_SEQUENCE_BEFORE,
            recreate  = "always",
            schema    = None,
        ) as batch_op:
            for name in TIMESTAMP_COLUMNS:
                if name not in columns:
                    batch_op.add_column(_timestamp_column(name))


def downgrade() -> None:
    """Drop the columns this revision added, where they are present."""
    columns = _columns("print_sequence")
    if columns is not None and set(TIMESTAMP_COLUMNS) & columns:
        with op.batch_alter_table("print_sequence", schema=None) as batch_op:
            for name in TIMESTAMP_COLUMNS:
                if name in columns:
                    batch_op.drop_column(name)

    for table in reversed(SOFT_DELETE_TABLES):
        columns = _columns(table)
        if columns is None or "deleted_at" not in columns:
            continue
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column("deleted_at")
