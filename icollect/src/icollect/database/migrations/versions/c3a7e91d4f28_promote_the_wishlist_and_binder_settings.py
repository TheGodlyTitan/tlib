"""promote the wishlist and binder settings to columns

Gives `public_wishlist` and `public_binder` a nullable `Boolean` column
each, and moves any stored value out of `extras` into them. Both are
existing members, so either may already hold a player's choice.

The two settings also change page with this release, from Profile to
the wishlist's and the binder's own. That page lives on `SettingSpec`
rather than in the database, so it costs no data change and nothing
here.

Why the columns are nullable
----------------------------
NULL means unset, and unset means the default. A column carrying a
database default would write a concrete value for every player and
freeze each default at row-creation time, so retuning
`SETTINGS[setting].default` would stop moving anybody who had never
chosen. See `PlayerPreferences`.

Why the copy-out matters
------------------------
`SettingRepository` routes a setting by whether the table has a column
named for its slug. Once the column exists it is the only place the
repository looks, so a value left behind in `extras` reads as unset and
the player's choice silently reverts to the default.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. A column already present is left alone, and on
a brand-new database `player_settings` does not exist at all and
`create_all` builds the whole shape moments later. Running this twice
is a no-op.

Revision ID: c3a7e91d4f28
Revises: b1f6d3e82a47
Create Date: 2026-10-25 23:45:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union
import json

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3a7e91d4f28'
down_revision: Union[str, Sequence[str], None] = 'b1f6d3e82a47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_settings"

# The settings this revision promotes, each column named for its own
# slug. That naming is what lets `SettingRepository` derive the routing
# off the schema rather than from a table of its own, so a column named
# anything else is a column it cannot find.
PROMOTED = ("public_wishlist", "public_binder")

# Of those, the ones a player could already have changed. Their value
# is in `extras` and has to move with them.
STORED = PROMOTED

# How a boolean is spelled in `extras`. Written out rather than
# imported from `lib.enums`, because a migration reads the data the
# code of its day wrote and that spelling must not follow a later edit.
TRUE  = "true"
FALSE = "false"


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
    """Move every stored value from `extras` into its own column."""
    for player_id, extras in _extras():
        moved = {
            slug: extras.pop(slug)
            for slug in STORED
            if slug in extras
        }

        if not moved:
            continue

        values = {slug: text == TRUE for slug, text in moved.items()}
        _update(player_id, {**values, "extras": json.dumps(extras)})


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
            slug: TRUE if value else FALSE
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
            op.add_column(TABLE, sa.Column(slug, sa.Boolean, nullable=True))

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
