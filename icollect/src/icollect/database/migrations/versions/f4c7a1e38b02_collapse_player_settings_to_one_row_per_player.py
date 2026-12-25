"""collapse player settings to one row per player

Rebuilds `player_settings` on `player_id` alone. The three settings
something reads get a nullable column of their own; everything else
folds into an `extras` JSON object keyed by the setting's slug.

Why the columns are nullable
----------------------------
NULL means unset, and unset means the default. A column carrying a
database default would write a concrete value for every player and
freeze each default at row-creation time, so retuning
`SETTINGS[setting].default` would stop moving anybody who had never
chosen. See `PlayerPreferences`.

Why the fold is Python rather than SQL
--------------------------------------
Aggregating the rows into one JSON object per player is
`json_group_object` on SQLite and `jsonb_object_agg` on PostgreSQL. A
dialect branch inside a migration costs more than the loop does on a
table of this size.

Why the `play_mode` rows go first
---------------------------------
They hold a `PlayMode` slug, nothing reads them, and the toggle that
replaces the setting cannot decode one. They are deleted before the
fold rather than carried into `extras` as text no reader would
understand.

That half is one-way: the downgrade unfolds every surviving value back
into its own row and cannot bring back a deleted one. A player's play
mode changed nothing, so the loss is a preference about a feature that
does not exist.

Timestamps are not folded. Several rows with a pair each become one row
with a single pair, so the new row takes `CURRENT_TIMESTAMP` for both
and `changed_at` reads the migration rather than the player's last
change. Nothing above the model reads it.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `player_settings` does
not exist and `create_all` builds the collapsed shape moments later;
this revision steps aside. Running it twice is a no-op.

Revision ID: f4c7a1e38b02
Revises: e9b2f47c1a65
Create Date: 2026-10-25 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union
from collections import defaultdict
import json

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f4c7a1e38b02'
down_revision: Union[str, Sequence[str], None] = 'e9b2f47c1a65'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_settings"

# The settings this revision promotes to a column of their own, each
# named for its own slug. That naming is what lets `SettingRepository`
# derive the routing off the schema rather than from a table of its
# own, so a column named anything else is a column it cannot find.
CHOICES  = ("account_timezone",)
BOOLEANS = ("level_up_messages", "payment_receipts")
PROMOTED = CHOICES + BOOLEANS

# How a boolean is spelled in the old `value` column. Written out
# rather than imported from `lib.enums`, because a migration reads the
# data the schema of its day wrote and that spelling must not follow a
# later edit.
TRUE  = "true"
FALSE = "false"

# `PLAY_MODE` is retired by this release. See the module docstring.
RETIRED = ("play_mode",)


def _timestamps() -> tuple[sa.Column, ...]:
    """The `TimestampMixin` pair, which both shapes carry unchanged."""
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default = sa.text("(CURRENT_TIMESTAMP)"),
            nullable       = False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default = sa.text("(CURRENT_TIMESTAMP)"),
            nullable       = False,
        ),
    )


def _create_old() -> sa.Table:
    """
    Build the row-per-setting table this revision replaces.

    Goes through `op.create_table` rather than `Table.create`, which
    cannot compile the foreign key: it resolves `players` through the
    metadata the table sits on, and a revision defines one table at a
    time.

    Returns
    -------
    `sa.Table`
        The created table, for the insert that follows.
    """
    return op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger, nullable=False),
        sa.Column("setting", sa.String, nullable=False),
        sa.Column("value", sa.String(16), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("player_id", "setting"),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="CASCADE",
        ),
    )


def _create_new() -> sa.Table:
    """
    Build the one-row-per-player table this revision collapses to.

    Returns
    -------
    `sa.Table`
        The created table, every setting column nullable, for the
        insert that follows.
    """
    return op.create_table(
        TABLE,
        sa.Column("player_id", sa.BigInteger, nullable=False),
        sa.Column("account_timezone", sa.String, nullable=True),
        sa.Column("level_up_messages", sa.Boolean, nullable=True),
        sa.Column("payment_receipts", sa.Boolean, nullable=True),
        sa.Column("extras", sa.JSON, nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("player_id"),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="CASCADE",
        ),
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _columns() -> set[str] | None:
    """
    Return the table's column names, or None if it does not exist.

    Reflected fresh on every call, matching the earlier revisions: the
    table is dropped and rebuilt mid-migration, so a cached inspector
    would go stale.
    """
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(TABLE):
        return None
    return {column["name"] for column in inspector.get_columns(TABLE)}


def _drop_retired() -> None:
    """Delete every row for a setting this release no longer keeps."""
    statement = sa.text(f"DELETE FROM {TABLE} WHERE setting = :slug")
    for slug in RETIRED:
        op.get_bind().execute(statement, {"slug": slug})


def _fold() -> list[dict]:
    """
    Read the row-per-setting table and split each player two ways.

    A slug naming a promoted column is written to it, decoded the way
    `SettingSpec.decode` does; everything else keeps the text it
    already held, under its slug in `extras`.

    Returns
    -------
    `list[dict]`
        One insert mapping per player, every key present so the rows
        go in as one executemany.
    """
    rows = op.get_bind().execute(
        sa.text(f"SELECT player_id, setting, value FROM {TABLE}"),
    )

    folded: dict[int, dict[str, str]] = defaultdict(dict)
    for player_id, setting, value in rows:
        folded[player_id][setting] = value

    built: list[dict] = []
    for player_id, values in folded.items():
        row: dict = dict(
            player_id = player_id,
            extras    = {
                slug: text
                for slug, text in values.items()
                if slug not in PROMOTED
            },
        )

        for slug in CHOICES:
            row[slug] = values.get(slug)

        for slug in BOOLEANS:
            stored    = values.get(slug)
            row[slug] = None if stored is None else stored == TRUE

        built.append(row)

    return built


def _unfold() -> list[dict]:
    """
    Read the collapsed table and give every stored value its own row.

    A NULL column and an absent `extras` key both mean unset, so
    neither produces a row. `extras` is read as text and decoded here,
    because a plain `text()` select carries no type to do it.

    Returns
    -------
    `list[dict]`
        One insert mapping per player per setting they have chosen.
    """
    promoted = ", ".join(PROMOTED)
    rows     = op.get_bind().execute(
        sa.text(f"SELECT player_id, {promoted}, extras FROM {TABLE}"),
    )

    built: list[dict] = []
    for row in rows:
        player_id = row[0]
        values    = dict(zip(PROMOTED, row[1:-1]))
        extras    = json.loads(row[-1]) if row[-1] else {}

        for slug in CHOICES:
            stored = values[slug]
            if stored is not None:
                built.append(dict(
                    player_id = player_id,
                    setting   = slug,
                    value     = stored,
                ))

        for slug in BOOLEANS:
            stored = values[slug]
            if stored is not None:
                built.append(dict(
                    player_id = player_id,
                    setting   = slug,
                    value     = TRUE if stored else FALSE,
                ))

        for slug, text in extras.items():
            built.append(dict(
                player_id = player_id,
                setting   = slug,
                value     = text,
            ))

    return built


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Fold every player's rows into one, and split each two ways."""
    columns = _columns()

    if columns is None or "setting" not in columns:
        return

    _drop_retired()
    folded = _fold()

    op.drop_table(TABLE)
    table = _create_new()

    if folded:
        op.get_bind().execute(table.insert(), folded)


def downgrade() -> None:
    """
    Give every stored value its own row again.

    A `play_mode` row deleted on the way up stays deleted. See the
    module docstring.
    """
    columns = _columns()

    if columns is None or "setting" in columns:
        return

    unfolded = _unfold()

    op.drop_table(TABLE)
    table = _create_old()

    if unfolded:
        op.get_bind().execute(table.insert(), unfolded)
