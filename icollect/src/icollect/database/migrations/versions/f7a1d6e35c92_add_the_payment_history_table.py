"""add the payment history table

Creates `payment_history`, one row per movement of currency into or out
of a player's balance.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `create_all` builds
the whole schema moments later and this revision steps aside; on an
existing database the table is missing and this revision is what adds
it. Running it twice is a no-op.

Unlike `d4a7e1c2b903` there are no `REQUIRED` tables to check for. A
history log holds plain ID columns and no foreign keys — see
`HistoryLog` — so there is nothing for this table to hang off and
nothing whose absence would make creating it premature. The presence
check alone is the whole guard.

The revision exists even though `create_all` would produce this table
unaided, for the reason `d4a7e1c2b903` gives: `alembic upgrade head`
runs on every start, and a table reachable only through `create_all`
leaves the migration history unable to describe a later change to it.
`draw_history` is the table that already costs us that.

Revision ID: f7a1d6e35c92
Revises: e5b8c2f14a76
Create Date: 2026-10-05 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f7a1d6e35c92'
down_revision: Union[str, Sequence[str], None] = 'e5b8c2f14a76'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "payment_history"

# The columns carrying an index, each matching `index=True` on the
# model. Named explicitly rather than left to `create_table`, so the
# index names in a migrated database match the ones `create_all`
# produces on a fresh one.
INDEXED = (
    "player_id",
    "type",
    "currency",
    "counterparty_id",
)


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
    """Create the payment log, on a database that lacks it."""
    if _has_table(TABLE):
        return

    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("balance", sa.Integer(), nullable=False),
        sa.Column("counterparty_id", sa.BigInteger(), nullable=True),
        sa.Column("reference", sa.String(), nullable=True),
        sa.Column(
            "paid_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "amount != 0",
            name="ck_payment_history_amount_nonzero",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    for column in INDEXED:
        op.create_index(
            f"ix_{TABLE}_{column}",
            TABLE,
            [column],
        )


def downgrade() -> None:
    """Drop the payment log, where this revision created it."""
    if not _has_table(TABLE):
        return

    for column in INDEXED:
        op.drop_index(f"ix_{TABLE}_{column}", table_name=TABLE)

    op.drop_table(TABLE)
