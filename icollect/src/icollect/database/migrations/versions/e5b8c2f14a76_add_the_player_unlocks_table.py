"""add the player unlocks table

Creates `player_unlocks`, one row per feature a player has earned,
keyed on `(player_id, unlock)`.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `players` does not
exist yet, so there is nothing to hang a foreign key on and `create_all`
builds the whole schema moments later; this revision steps aside. On an
existing database `players` is there and the new table is not, which is
the one case this revision is for. Running it twice is a no-op.

No backfill. An existing player at level 9 gets no rows here and does
not need any: `LevelingService.ensure_unlocks` grants every unlock at or
below their level the first time anything reads their progression, so
the table fills itself from the live curve rather than from a snapshot
of it taken now. A backfill written here would also have to read
`leveling.yml`, which a migration has no business doing.

Revision ID: e5b8c2f14a76
Revises: d4a7e1c2b903
Create Date: 2026-10-05 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5b8c2f14a76'
down_revision: Union[str, Sequence[str], None] = 'd4a7e1c2b903'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_unlocks"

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
    """Create the unlocks table, on a database ready to hold it."""
    if _has_table(TABLE):
        return

    if not all(_has_table(table) for table in REQUIRED):
        return

    op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("unlock", sa.String(), nullable=False),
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
        sa.PrimaryKeyConstraint("player_id", "unlock"),
    )


def downgrade() -> None:
    """Drop the unlocks table, where this revision created it."""
    if not _has_table(TABLE):
        return

    op.drop_table(TABLE)
