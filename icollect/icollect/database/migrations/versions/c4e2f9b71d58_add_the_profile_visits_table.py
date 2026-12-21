"""add the profile visits table

Creates `profile_visits`, one row per visitor per profile carrying the
day that visitor last looked, keyed on `(player_id, visitor_id)`.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `players` does not
exist yet, so there is nothing to hang the foreign key on and
`create_all` builds the whole schema moments later; this revision steps
aside. On an existing database `players` is there and the new table is
not, which is the one case this revision is for. Running it twice is a
no-op.

Only `player_id` carries a foreign key, and it cascades like every other
per-player table. `visitor_id` deliberately has none: a visitor who
deletes their account does not unmake the visit, and a cascade from that
side would lower a figure the owner has already been shown. See
`ProfileVisit`.

Revision ID: c4e2f9b71d58
Revises: b2e9c47a1d38
Create Date: 2026-10-08 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4e2f9b71d58'
down_revision: Union[str, Sequence[str], None] = 'b2e9c47a1d38'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "profile_visits"

# The table this one hangs off. Its absence means a brand-new database,
# which `create_all` is about to build in full.
REQUIRED = ("players",)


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
    """Create the visits table, on a database ready to hold it."""
    if _has_table(TABLE):
        return

    if not all(_has_table(table) for table in REQUIRED):
        return

    op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("visitor_id", sa.BigInteger(), nullable=False),
        sa.Column("visited_on", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("player_id", "visitor_id"),
    )


def downgrade() -> None:
    """Drop the visits table, where this revision created it."""
    if not _has_table(TABLE):
        return

    op.drop_table(TABLE)
