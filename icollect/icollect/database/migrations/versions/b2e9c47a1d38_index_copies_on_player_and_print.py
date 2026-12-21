"""index copies on player and print

Creates `ix_copies_player_print` on `copies (player_id, print_id)`, the
index behind `CopyRepository.counts_by_print`.

The binder groups a player's copies by print once per level of
navigation. `player_id` was already covered, incidentally, as the
leading column of `uq_copy_player_tag`, so the filter was never the
problem. Grouping under it was: SQLite answered the grouped read with
`SEARCH copies USING INDEX sqlite_autoindex_copies_3 (player_id=?)`
followed by `USE TEMP B-TREE FOR GROUP BY`, and this index removes the
second step. It also means the read no longer depends on an index that
exists to enforce tag uniqueness and could be changed by anyone
retuning tag allocation.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `copies` does not
exist yet and `create_all` builds the table with this index moments
later, since `CardCopy.__table_args__` declares it; this revision steps
aside. On an existing database the table is there and the index is not,
which is the one case this revision is for. Running it twice is a
no-op.

`create_all` never alters an existing table, which is why declaring the
index on the model is not enough on its own and this revision exists.

Revision ID: b2e9c47a1d38
Revises: a9c4e71b58d3
Create Date: 2026-10-08 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2e9c47a1d38'
down_revision: Union[str, Sequence[str], None] = 'a9c4e71b58d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE   = "copies"
INDEX   = "ix_copies_player_print"
COLUMNS = ("player_id", "print_id")


def _has_table(table: str) -> bool:
    """
    Return whether `table` exists right now.

    Reflected fresh on every call, matching the earlier revisions: batch
    mode can rebuild a table, so a cached inspector would go stale
    mid-migration.
    """
    return sa.inspect(op.get_bind()).has_table(table)


def _has_index(table: str, index: str) -> bool:
    """
    Return whether `table` already carries `index`.

    Answers False for a table that does not exist, so a caller can ask
    in either order.
    """
    if not _has_table(table):
        return False

    inspector = sa.inspect(op.get_bind())
    return any(
        existing["name"] == index
        for existing in inspector.get_indexes(table)
    )


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Add the index, on a database that has the table and not it."""
    if not _has_table(TABLE):
        return

    if _has_index(TABLE, INDEX):
        return

    op.create_index(INDEX, TABLE, list(COLUMNS))


def downgrade() -> None:
    """Drop the index, where this revision created it."""
    if not _has_index(TABLE, INDEX):
        return

    op.drop_index(INDEX, table_name=TABLE)
