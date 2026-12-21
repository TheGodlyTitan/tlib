"""add the player settings table

Creates `player_settings`, one row per setting a player has changed
away from its default, keyed on `(player_id, setting)`.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `players` does not
exist yet, so there is nothing to hang a foreign key on and `create_all`
builds the whole schema moments later; this revision steps aside. On an
existing database `players` is there and the new table is not, which is
the one case this revision is for. Running it twice is a no-op.

No backfill, and none worth wanting. A row here records a choice the
player made, and an existing player has made none — they hold the
defaults from `SETTINGS` until they open the menu, which is exactly
what an empty table means. Writing a row per player per setting would
also freeze today's defaults against every existing account, which is
the one thing the sparse table exists to avoid.

Revision ID: a9c4e71b58d3
Revises: f7a1d6e35c92
Create Date: 2026-10-05 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a9c4e71b58d3'
down_revision: Union[str, Sequence[str], None] = 'f7a1d6e35c92'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_settings"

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
    """Create the settings table, on a database ready to hold it."""
    if _has_table(TABLE):
        return

    if not all(_has_table(table) for table in REQUIRED):
        return

    op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("setting", sa.String(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("player_id", "setting"),
    )


def downgrade() -> None:
    """Drop the settings table, where this revision created it."""
    if not _has_table(TABLE):
        return

    op.drop_table(TABLE)
