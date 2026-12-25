"""generalise player settings to a value column

Replaces `player_settings.enabled` with `value`, a text column holding
every setting's stored form, then brings the existing rows in line with
the v2 `Setting` members: five slugs are renamed and ten are retired.

Why a text column
-----------------
`PLAY_MODE` is not a toggle, and a boolean column cannot hold it. One
text column holds a toggle and a mode alike, decoded by the setting's
own `SettingSpec`, so the next setting that is not a toggle costs an
enum member and no migration. See `PlayerSetting`.

Why the deletes are not optional
--------------------------------
`setting` is a `StringEnum(Setting)`, which raises
`DatabaseDecodeError` on a slug it cannot map. The ten retired
settings govern features that were never built, and a row for one left
in place would fail every read of that player's settings — not just a
read of the retired setting. They go.

That half is one-way: a downgrade restores the column and the five
renames, and cannot bring back a deleted row. The settings concerned
were unreachable from the menu and read by nothing, so the loss is a
player's choice about a feature that does not exist.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. On a brand-new database `player_settings` does
not exist and `create_all` builds it with `value` moments later; this
revision steps aside. Running it twice is a no-op.

Revision ID: a1d94c73e2b6
Revises: c4e2f9b71d58
Create Date: 2026-10-09 12:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1d94c73e2b6'
down_revision: Union[str, Sequence[str], None] = 'c4e2f9b71d58'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_settings"

OLD_COLUMN = "enabled"
NEW_COLUMN = "value"

# Settings that survived v2 under a new name, old slug to new. A
# player's choice is carried across rather than reset: the setting is
# the same preference about the same thing, renamed to say which
# feature page it now sits on.
RENAMED = {
    "allow_broadcasts":          "draw_broadcast",
    "reveal_draws":              "draw_reveals",
    "display_balances":          "public_balances",
    "notify_game_announcements": "game_announcements",
    "notify_received_payments":  "payment_receipts",
}

# Settings v2 dropped. Each governed a feature that does not exist, so
# no row here was ever read — but `StringEnum(Setting)` cannot decode
# the slug, so leaving one would break reads of the whole player.
RETIRED = (
    "trade_offers",
    "notify_game_updates",
    "notify_system_rewards",
    "notify_daily_rewards",
    "notify_trade_offers",
    "notify_lottery_results",
    "notify_complete_grades",
    "notify_quest_refreshes",
    "notify_auction_sales",
    "notify_marketplace_sales",
)


def _settings_table(*columns: sa.Column) -> sa.Table:
    """
    The table's shape around whichever value columns it currently has.

    Batch mode needs an explicit definition to copy from, because
    reflecting SQLite's DDL loses the foreign key's `ON DELETE CASCADE`
    — the breakage `3bc3f4270204` already had to undo once.

    Parameters
    ----------
    *columns : `sa.Column`
        The value column, or columns, the table holds at this point in
        the migration. Everything else is fixed.

    Returns
    -------
    `sa.Table`
        The table as it stands, on a metadata of its own.
    """
    return sa.Table(
        TABLE,
        sa.MetaData(),
        sa.Column("player_id", sa.BigInteger, nullable=False),
        sa.Column("setting", sa.String, nullable=False),
        *columns,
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
        sa.PrimaryKeyConstraint("player_id", "setting"),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="CASCADE",
        ),
    )


def _enabled_column() -> sa.Column:
    """The boolean column this revision replaces."""
    return sa.Column(OLD_COLUMN, sa.Boolean, nullable=False)


def _value_column(*, nullable: bool) -> sa.Column:
    """
    The text column this revision introduces.

    Added nullable so SQLite accepts a plain `ADD COLUMN` with no
    rebuild, then tightened to NOT NULL once every row carries a value.
    """
    return sa.Column(NEW_COLUMN, sa.String(16), nullable=nullable)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _columns() -> set[str] | None:
    """
    Return the table's column names, or None if it does not exist.

    Reflected fresh on every call, matching the earlier revisions:
    batch mode rebuilds the table, so a cached inspector would go stale
    mid-migration.
    """
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(TABLE):
        return None
    return {column["name"] for column in inspector.get_columns(TABLE)}


def _rename(mapping: dict[str, str]) -> None:
    """
    Rewrite each slug in `mapping` to the one it maps to.

    Parameters
    ----------
    mapping : `dict[str, str]`
        Slugs to rewrite, current name to new name.
    """
    statement = sa.text(
        f"UPDATE {TABLE} SET setting = :new WHERE setting = :old",
    )
    for old, new in mapping.items():
        op.get_bind().execute(statement, {"old": old, "new": new})


def _drop_retired() -> None:
    """Delete every row for a setting v2 no longer defines."""
    statement = sa.text(f"DELETE FROM {TABLE} WHERE setting = :slug")
    for slug in RETIRED:
        op.get_bind().execute(statement, {"slug": slug})


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Swap the boolean column for the text one, and resettle the rows."""
    columns = _columns()

    # Runs only where there is an `enabled` column to replace. Asking
    # whether `value` is absent instead would also fire on a table
    # that has moved past this shape entirely, and `f4c7a1e38b02`
    # leaves one with neither column.
    if columns is None or OLD_COLUMN not in columns:
        return

    op.add_column(TABLE, _value_column(nullable=True))

    op.execute(
        f"UPDATE {TABLE} "
        f"SET {NEW_COLUMN} = "
        f"CASE WHEN {OLD_COLUMN} THEN 'true' ELSE 'false' END",
    )

    _drop_retired()
    _rename(RENAMED)

    # recreate="always": SQLite cannot drop a column or tighten one to
    # NOT NULL in place, and the explicit copy_from is what keeps the
    # cascade. See `_settings_table`.
    with op.batch_alter_table(
        TABLE,
        copy_from = _settings_table(
            _enabled_column(),
            _value_column(nullable=True),
        ),
        recreate  = "always",
        schema    = None,
    ) as batch_op:
        batch_op.drop_column(OLD_COLUMN)
        batch_op.alter_column(NEW_COLUMN, nullable=False)


def downgrade() -> None:
    """
    Put the boolean column back, with the renames undone.

    A row deleted on the way up stays deleted — see the module
    docstring. Every surviving row decodes, because a mode setting
    cannot have existed before this revision.
    """
    columns = _columns()

    if columns is None or NEW_COLUMN not in columns:
        return

    op.add_column(TABLE, sa.Column(OLD_COLUMN, sa.Boolean, nullable=True))

    op.execute(
        f"UPDATE {TABLE} "
        f"SET {OLD_COLUMN} = ({NEW_COLUMN} = 'true')",
    )

    _rename({new: old for old, new in RENAMED.items()})

    with op.batch_alter_table(
        TABLE,
        copy_from = _settings_table(
            sa.Column(OLD_COLUMN, sa.Boolean, nullable=True),
            _value_column(nullable=False),
        ),
        recreate  = "always",
        schema    = None,
    ) as batch_op:
        batch_op.drop_column(NEW_COLUMN)
        batch_op.alter_column(OLD_COLUMN, nullable=False)
