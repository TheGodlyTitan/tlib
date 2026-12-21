"""promote the draw settings

Gives `draw_images`, `draw_broadcast` and `draw_reveals` a nullable
`Boolean` column each, and moves any value a player had already
chosen out of `extras` into it.

All three are existing members, so any of them may arrive holding a
choice. Skipping the copy-out would leave the column NULL for every
player who had switched one off, and NULL means unset, so their
setting would silently revert to on.

Why the columns are nullable
----------------------------
NULL means unset, and unset means the default. A column carrying a
database default would write a concrete value for every player and
freeze each default at row-creation time, so retuning
`SETTINGS[setting].default` would stop moving anybody who had never
chosen. See `PlayerPreferences`.

Why the column is named for the slug
-----------------------------------
`SettingRepository` routes a setting by whether the table has a column
named for it. A column named anything else is one the repository
cannot find, so the setting would go on reading `extras` with nothing
raised.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. A column already present is left alone, and on
a brand-new database `player_settings` does not exist at all and
`create_all` builds the whole shape moments later. Running this twice
is a no-op.

Revision ID: c6e18b4f2a93
Revises: b4d93a1e7c52
Create Date: 2026-10-26 04:50:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union
import json

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c6e18b4f2a93'
down_revision: Union[str, Sequence[str], None] = 'b4d93a1e7c52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

TABLE = "player_settings"

# The settings this revision promotes, each column named for its own
# slug. That naming is what lets `SettingRepository` derive the routing
# off the schema rather than from a table of its own, so a column named
# anything else is a column it cannot find.
PROMOTED = ("draw_images", "draw_broadcast", "draw_reveals")

# Of those, the ones a player could already have changed. All three:
# every one of them has been a `Setting` member since before the
# column split, so any row's `extras` may be holding one.
STORED: tuple[str, ...] = PROMOTED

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
