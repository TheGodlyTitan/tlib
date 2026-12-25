"""add the player stats table

Creates `player_stats`, one row per player per achievement counter,
keyed on `(player_id, stat)`, and fills the four draw counters from the
draw log.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `players` does not
exist yet, so there is nothing to hang a foreign key on and `create_all`
builds the whole schema moments later; this revision steps aside. On an
existing database `players` is there and the new table is not, which is
the one case this revision is for. Running it twice is a no-op.

Why this one backfills
----------------------
An achievement counter decides whether a ladder has been climbed, and
every existing player has climbed part of it already. Starting them at
zero would make a veteran re-earn the first draw tier and never reach
the tiers they passed months ago.

`draws_total` and the three rarity buckets are the four counters
`draw_history` can answer exactly, so they are the four this fills and
the only ones. A counter for an action the log does not record is left
at zero, which is the honest value for it.

The log is the authority here rather than the counters, so this is also
the repair: a counter found drifted later is rebuilt by the same four
statements.

Rarity is read through `cards` rather than stored on the log, and the
slugs are spelled out rather than imported from `CardRarity`. A
migration states the shape it ran against, and an enum edited later must
not change what this revision did.

Draws by a player since hard-deleted stay out of it. `draw_history` has
no foreign key to `players`, so those rows outlive the account and the
`player_stats` foreign key would reject them.

Revision ID: b7e4c9a21f58
Revises: a3f6b1d87e24
Create Date: 2026-10-17 12:30:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7e4c9a21f58'
down_revision: Union[str, Sequence[str], None] = 'a3f6b1d87e24'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_stats"

# The table this one hangs off. Its absence means a brand-new database,
# which `create_all` is about to build in full.
REQUIRED = ("players",)

# What the backfill reads. A database without both has no draws to
# count, which is not an error; the counters simply start at zero.
SOURCES = ("draw_history", "cards")

# Counter slug to the rarities it counts, as `CardRarity` spelled them
# when this revision was written. None counts every draw.
COUNTERS: dict[str, tuple[str, ...] | None] = {
    "draws_total":    None,
    "draws_common":   ("tcg_common", "pkt_common"),
    "draws_uncommon": ("tcg_uncommon", "pkt_uncommon"),
    "draws_rare":     ("tcg_rare", "pkt_rare"),
}


def _has_table(table: str) -> bool:
    """
    Return whether `table` exists right now.

    Reflected fresh on every call, matching the earlier revisions: batch
    mode can rebuild a table, so a cached inspector would go stale
    mid-migration.
    """
    return sa.inspect(op.get_bind()).has_table(table)


def _backfill(stat: str, rarities: tuple[str, ...] | None) -> str:
    """
    Render the statement filling one counter from the draw log.

    Parameters
    ----------
    stat : `str`
        The counter's stored slug.
    rarities : `tuple[str, ...]` | `None`
        The rarities it counts, or None to count every draw.

    Returns
    -------
    `str`
        One `INSERT ... SELECT`, grouped per player. A player with no
        draws of a counted rarity gets no row, which reads back as
        zero.
    """
    join  = ""
    where = ""
    if rarities is not None:
        slugs = ", ".join(f"'{rarity}'" for rarity in rarities)
        join  = " JOIN cards AS c ON c.id = d.card_id"
        where = f" AND c.rarity IN ({slugs})"

    return (
        f"INSERT INTO {TABLE}"
        " (player_id, stat, value, created_at, updated_at)"
        f" SELECT d.player_id, '{stat}', COUNT(*),"
        " CURRENT_TIMESTAMP, CURRENT_TIMESTAMP"
        f" FROM draw_history AS d{join}"
        " WHERE d.player_id IN (SELECT id FROM players)"
        f"{where}"
        " GROUP BY d.player_id"
    )


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Create the stats table and fill it from the draw log."""
    if _has_table(TABLE):
        return

    if not all(_has_table(table) for table in REQUIRED):
        return

    op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("stat", sa.String(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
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
        sa.PrimaryKeyConstraint("player_id", "stat"),
    )

    if not all(_has_table(table) for table in SOURCES):
        return

    for stat, rarities in COUNTERS.items():
        op.execute(_backfill(stat, rarities))


def downgrade() -> None:
    """Drop the stats table, where this revision created it."""
    if not _has_table(TABLE):
        return

    op.drop_table(TABLE)
