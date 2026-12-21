"""add the wishlist entries table

Creates `wishlist_entries`, one row per print a player is looking for,
keyed on `(player_id, print_id)`.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `players` does not
exist yet, so there is nothing to hang a foreign key on and `create_all`
builds the whole schema moments later; this revision steps aside. On an
existing database `players` and `prints` are both there and the new
table is not, which is the one case this revision is for. Running it
twice is a no-op.

The table is new, so `create_all` alone would in fact produce it with
its `ON DELETE` clauses intact. The revision exists anyway: `alembic
upgrade head` runs on every start, and a table reachable only through
`create_all` leaves the migration history unable to describe a later
change to it. Revision `3bc3f4270204` is what that gap costs.

Both foreign keys cascade. The player one matches every other
per-player table. The print one deliberately does not match
`copies.print_id`, which restricts: a copy is property and must not
vanish under its owner, while a wish is an intention that means nothing
once its print is gone. See `WishlistEntry` for the second reason,
which is that `PrintRepository.RESTRICTED_BY` names one table and would
misreport a wish as a copy.

Revision ID: d4a7e1c2b903
Revises: c1f8a2d94b07
Create Date: 2026-10-04 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4a7e1c2b903'
down_revision: Union[str, Sequence[str], None] = 'c1f8a2d94b07'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "wishlist_entries"

# The tables this one hangs off. Their absence means a brand-new
# database, which `create_all` is about to build in full.
REQUIRED = ("players", "prints")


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
    """Create the wishlist table, on a database ready to hold it."""
    if _has_table(TABLE):
        return

    if not all(_has_table(table) for table in REQUIRED):
        return

    op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("print_id", sa.String(), nullable=False),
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
            ["print_id"],
            ["prints.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("player_id", "print_id"),
    )


def downgrade() -> None:
    """Drop the wishlist table, where this revision created it."""
    if not _has_table(TABLE):
        return

    op.drop_table(TABLE)
