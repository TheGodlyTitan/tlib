"""add the daily claims table

Creates `daily_claims`, one row per player per claimed UTC day carrying
the streak that claim reached, keyed on `(player_id, claimed_on)`.

Purely additive. One `CREATE TABLE` and no index, so no existing row is
touched and no existing column changes.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `players` does not
exist yet, so there is nothing to hang the foreign key on and
`create_all` builds the whole schema moments later; this revision steps
aside. On an existing database `players` is there and the new table is
not, which is the one case this revision is for. Running it twice is a
no-op.

`create_all` only ever creates, so this revision is the only path that
adds the table to a database that already has the rest.

`PaymentType.DAILY_REWARD` arrives in the same change and needs no
schema work: `PaymentHistory.type` is an unconstrained `String`.

Revision ID: e9b2f47c1a65
Revises: d8c3a5e97f14
Create Date: 2026-10-22 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e9b2f47c1a65'
down_revision: Union[str, Sequence[str], None] = 'd8c3a5e97f14'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "daily_claims"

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
    """Create the claims table, on a database ready to hold it."""
    if _has_table(TABLE):
        return

    if not all(_has_table(table) for table in REQUIRED):
        return

    op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("claimed_on", sa.Date(), nullable=False),
        sa.Column("streak", sa.Integer(), nullable=False),
        sa.Column(
            "claimed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("player_id", "claimed_on"),
    )


def downgrade() -> None:
    """Drop the claims table, where this revision created it."""
    if not _has_table(TABLE):
        return

    op.drop_table(TABLE)
