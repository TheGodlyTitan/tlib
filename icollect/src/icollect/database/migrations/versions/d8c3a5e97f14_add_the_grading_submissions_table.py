"""add the grading submissions table

Creates `grading_submissions`, one row per copy a player has sent to be
graded, plus the `(player_id, status)` index both of the feature's reads
go through.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `players` and `copies`
do not exist yet, so there is nothing to hang the foreign keys on and
`create_all` builds the whole schema moments later; this revision steps
aside. On an existing database both are there and the new table is not,
which is the one case this revision is for. Running it twice is a no-op.

No backfill, and none is possible. Nothing has ever graded a copy —
`copies.grade` is null on every row in the database — so there is no
history to reconstruct submissions from. The table fills from the first
submission onwards.

`print_id` carries no foreign key of its own, matching the model. It is
a denormalised copy of `copies.print_id`, kept so a resolved submission
can still be rendered once its copy has been soft-deleted, and a
constraint on it would only restate one the copy already holds.

Revision ID: d8c3a5e97f14
Revises: b7e4c9a21f58
Create Date: 2026-10-21 10:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8c3a5e97f14'
down_revision: Union[str, Sequence[str], None] = 'b7e4c9a21f58'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "grading_submissions"

INDEX = "ix_grading_player_status"

# The two tables this one hangs off. Either being absent means a
# brand-new database, which `create_all` is about to build in full.
REQUIRED = ("players", "copies")


def _has_table(table: str) -> bool:
    """
    Return whether `table` exists right now.

    Reflected fresh on every call, matching the earlier revisions: batch
    mode can rebuild a table, so a cached inspector would go stale
    mid-migration.
    """
    return sa.inspect(op.get_bind()).has_table(table)


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Create the grading table, on a database ready to hold it."""
    if _has_table(TABLE):
        return

    if not all(_has_table(table) for table in REQUIRED):
        return

    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("copy_id", sa.Uuid(), nullable=False),
        sa.Column("print_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("grade", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "finishes_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "resolved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["copy_id"],
            ["copies.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(INDEX, TABLE, ["player_id", "status"])


def downgrade() -> None:
    """Drop the grading table, where this revision created it."""
    if not _has_table(TABLE):
        return

    op.drop_index(INDEX, table_name=TABLE)
    op.drop_table(TABLE)
