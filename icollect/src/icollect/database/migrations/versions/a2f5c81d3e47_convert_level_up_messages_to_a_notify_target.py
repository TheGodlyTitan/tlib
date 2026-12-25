"""convert level up messages to a notify target

Turns `level_up_messages` from a `Boolean` column into a text one
holding a `NotifyTarget` slug. False becomes `off`, true becomes
`channel`, and NULL stays NULL, because NULL means unset and unset
means the default, which this release moves from "on" to "channel".

The downgrade is lossy
----------------------
`off` comes back as false and both `channel` and `dm` come back as
true, which is the only mapping a boolean has room for. A player who
chose DM returns as simply wanting the message, and running this
revision forwards again would put them on `channel`.

Why the value is rewritten before the rebuild
---------------------------------------------
The `CASE` reads the boolean while it is still a boolean and writes
the slug into a column of its own. Writing text into the boolean and
rebuilding afterwards would lean on SQLite storing whatever it is
given, which no other backend does.

Why the rebuild names every column
----------------------------------
SQLite cannot change a column's type in place, so batch mode builds a
new table and copies into it. `copy_from` is what that new table is
built from: a column missing there is a column the rebuilt table does
not have, and the data in it is gone. Reflecting instead would lose
the foreign key's `ON DELETE CASCADE`, which is the breakage
`3bc3f4270204` already had to undo once. See `a1d94c73e2b6`, which
does the same rebuild on this table twice.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. A table that does not exist yet means
`create_all` builds the converted shape moments later, and a column
that is already text means this has run. Running it twice is a no-op.

Revision ID: a2f5c81d3e47
Revises: e7c14fa93b52
Create Date: 2026-10-26 03:50:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a2f5c81d3e47'
down_revision: Union[str, Sequence[str], None] = 'e7c14fa93b52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE  = "player_settings"
COLUMN = "level_up_messages"

# The converted value is written here first and renamed into place by
# the rebuild, so the `CASE` never writes text into a boolean column.
STAGING = "level_up_messages_converted"

# How a target is spelled in the column afterwards. Written out rather
# than imported from `lib.enums`, because a migration moves the data
# the code of its day wrote and that spelling must not follow a later
# edit.
OFF     = "off"
CHANNEL = "channel"

# Every other setting column the table holds at this revision, in the
# order the chain added them. Each one has to be named in `copy_from`
# or the rebuild drops it.
CHOICES  = ("account_timezone",)
BOOLEANS = (
    "payment_receipts",
    "public_profile",
    "public_views",
    "public_wishlist",
    "public_binder",
    "accept_payments",
    "confirm_grading",
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _column_type() -> str | None:
    """
    Return the converted column's current type, or None if there is
    no table yet.

    Reflected fresh rather than cached, because the shape changes
    mid-migration.
    """
    inspector = sa.inspect(op.get_bind())

    if not inspector.has_table(TABLE):
        return None

    for column in inspector.get_columns(TABLE):
        if column["name"] == COLUMN:
            return str(column["type"]).upper()

    return None


def _timestamps() -> tuple[sa.Column, ...]:
    """The `TimestampMixin` pair, which the rebuild carries unchanged."""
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


def _settings_table(*converted: sa.Column) -> sa.Table:
    """
    The table as it stands, around whichever `level_up_messages`
    columns it currently holds.

    Parameters
    ----------
    *converted : `sa.Column`
        The column being converted and the staging column beside it,
        in the order the live table holds them.

    Returns
    -------
    `sa.Table`
        The table as it stands, on a metadata of its own.
    """
    return sa.Table(
        TABLE,
        sa.MetaData(),
        sa.Column("player_id", sa.BigInteger, nullable=False),
        *(
            sa.Column(name, sa.String, nullable=True)
            for name in CHOICES
        ),
        *converted,
        *(
            sa.Column(name, sa.Boolean, nullable=True)
            for name in BOOLEANS
        ),
        sa.Column("extras", sa.JSON, nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("player_id"),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="CASCADE",
        ),
    )


def _rebuild(*converted: sa.Column) -> None:
    """
    Swap the staging column in for the one it replaces.

    recreate="always": SQLite cannot change a column's type in place,
    and the explicit `copy_from` is what keeps the cascade.
    """
    with op.batch_alter_table(
        TABLE,
        copy_from = _settings_table(*converted),
        recreate  = "always",
        schema    = None,
    ) as batch_op:
        batch_op.drop_column(COLUMN)
        batch_op.alter_column(STAGING, new_column_name=COLUMN)


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Rewrite every stored boolean as the target it stands for."""
    held = _column_type()

    if held is None or "BOOL" not in held:
        return

    op.add_column(TABLE, sa.Column(STAGING, sa.String, nullable=True))

    op.execute(
        f"UPDATE {TABLE} SET {STAGING} = CASE"
        f" WHEN {COLUMN} IS NULL THEN NULL"
        f" WHEN {COLUMN} THEN '{CHANNEL}'"
        f" ELSE '{OFF}' END",
    )

    _rebuild(
        sa.Column(COLUMN, sa.Boolean, nullable=True),
        sa.Column(STAGING, sa.String, nullable=True),
    )


def downgrade() -> None:
    """
    Put the boolean column back, folding the three targets into two.

    `off` becomes false and both `channel` and `dm` become true. See
    the module docstring.
    """
    held = _column_type()

    if held is None or "BOOL" in held:
        return

    op.add_column(TABLE, sa.Column(STAGING, sa.Boolean, nullable=True))

    op.execute(
        f"UPDATE {TABLE} SET {STAGING} = CASE"
        f" WHEN {COLUMN} IS NULL THEN NULL"
        f" WHEN {COLUMN} = '{OFF}' THEN 0"
        f" ELSE 1 END",
    )

    _rebuild(
        sa.Column(COLUMN, sa.String, nullable=True),
        sa.Column(STAGING, sa.Boolean, nullable=True),
    )
