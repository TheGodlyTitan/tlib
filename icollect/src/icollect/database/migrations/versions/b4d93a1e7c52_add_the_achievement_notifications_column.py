"""add the achievement notifications column

Gives `achievement_notifications` a nullable text column holding a
`NotifyTarget` slug. The setting arrives with this release, so no
player holds a value for it and there is nothing to move out of
`extras`.

Why this is not a copy of the four promotions before it
-------------------------------------------------------
Those add `sa.Boolean` and encode `"true"` and `"false"`. A target is
a choice, so the column is `sa.String` and the stored text is the
member's own value. The downgrade folds it back into `extras` as that
same text, which is what `SettingSpec.encode` produces for a choice.

Why the column is nullable
--------------------------
NULL means unset, and unset means the default. A column carrying a
database default would write a concrete value for every player and
freeze each default at row-creation time, so retuning
`SETTINGS[setting].default` would stop moving anybody who had never
chosen. See `PlayerPreferences`.

Why the column is named for the slug
------------------------------------
`SettingRepository` routes a setting by whether the table has a
column named for it. A column named anything else is one the
repository cannot find, so the setting would go on reading `extras`
with nothing raised.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. A column already present is left alone, and
on a brand-new database `player_settings` does not exist at all and
`create_all` builds the whole shape moments later. Running this twice
is a no-op.

Revision ID: b4d93a1e7c52
Revises: a2f5c81d3e47
Create Date: 2026-10-26 04:20:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union
import json

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b4d93a1e7c52'
down_revision: Union[str, Sequence[str], None] = 'a2f5c81d3e47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_settings"

# The settings this revision promotes, each column named for its own
# slug. That naming is what lets `SettingRepository` derive the
# routing off the schema rather than from a table of its own.
PROMOTED = ("achievement_notifications",)

# Of those, the ones a player could already have changed. None here:
# the member is new, so no row can be holding one.
STORED: tuple[str, ...] = ()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _columns() -> set[str] | None:
    """
    Return the table's column names, or None if it does not exist.

    Reflected fresh on every call, matching the earlier revisions: the
    shape changes mid-migration, so a cached inspector would go stale.
    """
    inspector = sa.inspect(op.get_bind())

    if not inspector.has_table(TABLE):
        return None

    return {column["name"] for column in inspector.get_columns(TABLE)}


def _extras() -> list[tuple[int, dict[str, str]]]:
    """
    Read every player's `extras` object, decoded.

    Materialised rather than streamed, because the rows are updated
    one at a time on the same connection.

    Returns
    -------
    `list[tuple[int, dict[str, str]]]`
        One pair per row, each the player's ID and their overrides.
    """
    rows = op.get_bind().execute(
        sa.text(f"SELECT player_id, extras FROM {TABLE}"),
    ).all()

    return [
        (row[0], json.loads(row[1]) if row[1] else {})
        for row in rows
    ]


def _update(player_id: int, values: dict, /) -> None:
    """
    Write one row's columns, `extras` among them.

    Parameters
    ----------
    values : `dict`
        Column name to value, holding `extras` as the JSON text to
        store. A whole new object every time, because the old one is
        replaced rather than mutated.
    """
    assignments = ", ".join(f"{column} = :{column}" for column in values)

    op.get_bind().execute(
        sa.text(
            f"UPDATE {TABLE} SET {assignments}"
            " WHERE player_id = :player_id",
        ),
        {**values, "player_id": player_id},
    )


def _copy_out() -> None:
    """
    Move every stored value from `extras` into its own column.

    The text moves across unchanged, because a choice is stored as
    the member's own value on both sides.
    """
    for player_id, extras in _extras():
        moved = {
            slug: extras.pop(slug)
            for slug in STORED
            if slug in extras
        }

        if not moved:
            continue

        _update(player_id, {**moved, "extras": json.dumps(extras)})


def _fold_back() -> None:
    """Encode every promoted column back into `extras`."""
    held = ", ".join(PROMOTED)
    rows = op.get_bind().execute(
        sa.text(f"SELECT player_id, {held}, extras FROM {TABLE}"),
    ).all()

    for row in rows:
        player_id = row[0]
        values    = dict(zip(PROMOTED, row[1:-1]))
        extras    = json.loads(row[-1]) if row[-1] else {}
        encoded   = {
            slug: value
            for slug, value in values.items()
            if value is not None
        }

        if not encoded:
            continue

        _update(player_id, {"extras": json.dumps(extras | encoded)})


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Add a column per promoted setting, carrying any stored value."""
    columns = _columns()

    if columns is None:
        return

    for slug in PROMOTED:
        if slug not in columns:
            op.add_column(TABLE, sa.Column(slug, sa.String, nullable=True))

    _copy_out()


def downgrade() -> None:
    """Put every promoted value back in `extras`, drop the columns."""
    columns = _columns()

    if columns is None or not set(PROMOTED) & columns:
        return

    _fold_back()

    for slug in PROMOTED:
        if slug in columns:
            op.drop_column(TABLE, slug)
