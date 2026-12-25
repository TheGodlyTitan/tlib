"""record odds and pity on draw history

Adds `odds` and `was_pity` to `draw_history`, so a draw's roll odds and
whether the pity pool produced it survive the response that reported them.

Neither value is recoverable after the fact. A print's odds depend on its
pool's filters and on the catalog as it stood at roll time, so a pool
rebuild or a content sync changes what the same print would roll at today
— reading current odds back to describe a past draw would be wrong rather
than merely stale. Pity is worse: it is a property of the player's streak
at that instant, and the counter it came from was reset by the same draw.

Both columns are nullable with no default. The honest value for a row
written before they existed is "unknown", and a stored `False` for
`was_pity` would be a claim the log cannot support. Nullable also keeps
this to a plain ALTER TABLE ADD COLUMN — SQLite refuses ADD COLUMN for a
non-constant default, and `draw_history` is the one table that grows
without bound, so a full table rebuild here is worth avoiding.

Guarded on the current schema, because migrations run *before*
`create_all` at startup: on a brand-new database the table does not exist
yet, and on an already-correct one the columns are already there. Both
cases are a no-op.

Revision ID: c1f8a2d94b07
Revises: 3bc3f4270204
Create Date: 2026-09-27 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c1f8a2d94b07'
down_revision: Union[str, Sequence[str], None] = '3bc3f4270204'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "draw_history"


def _new_columns() -> tuple[sa.Column, ...]:
    """
    Fresh column objects matching `DrawHistory`.

    Rebuilt per call rather than held as module constants: a `sa.Column`
    is bound to the table it is added to, so reusing one across upgrade
    and downgrade — or across a retry — reuses an already-bound object.
    """
    return (
        sa.Column("odds", sa.Float(), nullable=True),
        sa.Column("was_pity", sa.Boolean(), nullable=True),
    )


def _columns(table: str) -> set[str] | None:
    """
    Return the column names of `table`, or None if it doesn't exist.

    Reflected fresh on every call, matching the earlier revisions: batch
    mode can rebuild a table, so a cached inspector would go stale
    mid-migration.
    """
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(table):
        return None
    return {column["name"] for column in inspector.get_columns(table)}


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Add the roll columns the model expects, where they are missing."""
    existing = _columns(TABLE)
    if existing is None:
        return

    additions = [
        column for column in _new_columns()
        if column.name not in existing
    ]
    if not additions:
        return

    with op.batch_alter_table(TABLE, schema=None) as batch_op:
        for column in additions:
            batch_op.add_column(column)


def downgrade() -> None:
    """Drop the columns this revision added, where they are present."""
    existing = _columns(TABLE)
    if existing is None:
        return

    names = [column.name for column in _new_columns() if column.name in existing]
    if not names:
        return

    with op.batch_alter_table(TABLE, schema=None) as batch_op:
        for name in reversed(names):
            batch_op.drop_column(name)
