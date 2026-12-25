"""add the grading notifications

Two halves of one feature, so one revision.

`player_settings` gains a nullable `Boolean` column for
`grading_notifications`. The setting arrives with this release, so no
player holds a value for it and there is nothing to move out of
`extras`. The copy-out runs anyway, over an empty set of slugs, so
this half stays the same shape as the promotions before it.

`grading_submissions` gains a nullable `notified_at` and the index the
sweep reads it through, `ix_grading_status_notified` on
`(status, notified_at)`. Every row whose wait is already over is
stamped at its own `finishes_at`, because a NULL on one of those would
have the sweep DM every player about every card already sitting ready
the first time it fires. A row still running keeps its NULL and is
announced on time.

Why the settings column is nullable
-----------------------------------
NULL means unset, and unset means the default. A column carrying a
database default would write a concrete value for every player and
freeze each default at row-creation time, so retuning
`SETTINGS[setting].default` would stop moving anybody who had never
chosen. See `PlayerPreferences`.

Why the settings column is named for the slug
---------------------------------------------
`SettingRepository` routes a setting by whether the table has a column
named for it. A column named anything else is one the repository
cannot find, so the setting would go on reading `extras` with nothing
raised.

Guarded on the current schema, because migrations run *before*
`create_all` at startup. A column or an index already present is left
alone, and on a brand-new database neither table exists and
`create_all` builds both shapes moments later. Running this twice is a
no-op.

Revision ID: f1a4c8e26b73
Revises: d7f26a9c4b81
Create Date: 2026-10-28 09:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union
from datetime import datetime, UTC
import json

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f1a4c8e26b73'
down_revision: Union[str, Sequence[str], None] = 'd7f26a9c4b81'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── Targets ───────────────────────────────────────────────────────────────────

SETTINGS = "player_settings"

# The settings this revision promotes, each column named for its own
# slug. That naming is what lets `SettingRepository` derive the routing
# off the schema rather than from a table of its own, so a column named
# anything else is a column it cannot find.
PROMOTED = ("grading_notifications",)

# Of those, the ones a player could already have changed. None here:
# the member is new, so no row can be holding one.
STORED: tuple[str, ...] = ()

SUBMISSIONS = "grading_submissions"
NOTIFIED    = "notified_at"
INDEX       = "ix_grading_status_notified"
COLUMNS     = ("status", NOTIFIED)

# How a boolean is spelled in `extras`. Written out rather than
# imported from `lib.enums`, because a migration reads the data the
# code of its day wrote and that spelling must not follow a later edit.
TRUE  = "true"
FALSE = "false"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _columns(table: str, /) -> set[str] | None:
    """
    Return the table's column names, or None if it does not exist.

    Reflected fresh on every call, matching the earlier revisions: the
    shape changes mid-migration, so a cached inspector would go stale.
    """
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(table):
        return None
    return {column["name"] for column in inspector.get_columns(table)}


def _has_index(table: str, index: str, /) -> bool:
    """
    Return whether `table` already carries `index`.

    Answers False for a table that does not exist, so a caller can ask
    in either order.
    """
    inspector = sa.inspect(op.get_bind())

    if not inspector.has_table(table):
        return False

    return any(
        existing["name"] == index
        for existing in inspector.get_indexes(table)
    )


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
        sa.text(f"SELECT player_id, extras FROM {SETTINGS}"),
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
            f"UPDATE {SETTINGS} SET {assignments}"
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
        sa.text(f"SELECT player_id, {held}, extras FROM {SETTINGS}"),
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


def _stamp_finished() -> None:
    """
    Mark every submission whose wait is already over as told about.

    A finished row left NULL is one the sweep would read as waiting to
    be announced, so without this the first firing after the upgrade
    DMs every player about every card already sitting ready.

    A row still running is left NULL on purpose. Its wait ends after
    the upgrade, so the sweep announces it on time like any other, and
    stamping it here would be the one submission a player never hears
    about.
    """
    # Naive UTC, space-separated, which is exactly the text
    # `UTCDateTime` writes. A bind on a raw statement carries no type
    # for the driver to convert, so the comparison is made against the
    # stored spelling rather than against a value it has to adapt.
    now = datetime.now(UTC).replace(tzinfo=None).isoformat(sep=" ")

    op.get_bind().execute(
        sa.text(
            f"UPDATE {SUBMISSIONS} SET {NOTIFIED} = finishes_at"
            f" WHERE {NOTIFIED} IS NULL AND finishes_at <= :now",
        ),
        {"now": now},
    )


# ── Migration ─────────────────────────────────────────────────────────────────

def upgrade() -> None:
    """Promote the setting, then add the stamp and its index."""
    _upgrade_settings()
    _upgrade_submissions()


def _upgrade_settings() -> None:
    """Add a column per promoted setting, carrying any stored value."""
    columns = _columns(SETTINGS)

    if columns is None:
        return

    for slug in PROMOTED:
        if slug not in columns:
            op.add_column(
                SETTINGS, sa.Column(slug, sa.Boolean, nullable=True),
            )

    _copy_out()


def _upgrade_submissions() -> None:
    """Add `notified_at` and its index, stamping the rows already there."""
    columns = _columns(SUBMISSIONS)

    if columns is None:
        return

    if NOTIFIED not in columns:
        op.add_column(
            SUBMISSIONS,
            sa.Column(NOTIFIED, sa.DateTime(timezone=True), nullable=True),
        )
        _stamp_finished()

    if not _has_index(SUBMISSIONS, INDEX):
        op.create_index(INDEX, SUBMISSIONS, list(COLUMNS))


def downgrade() -> None:
    """Drop the stamp and its index, then demote the setting."""
    _downgrade_submissions()
    _downgrade_settings()


def _downgrade_submissions() -> None:
    """Drop the index and the column, where this revision added them."""
    if _has_index(SUBMISSIONS, INDEX):
        op.drop_index(INDEX, table_name=SUBMISSIONS)

    columns = _columns(SUBMISSIONS)

    if columns is not None and NOTIFIED in columns:
        op.drop_column(SUBMISSIONS, NOTIFIED)


def _downgrade_settings() -> None:
    """Put every promoted value back in `extras`, drop the columns."""
    columns = _columns(SETTINGS)

    if columns is None or not set(PROMOTED) & columns:
        return

    _fold_back()

    for slug in PROMOTED:
        if slug in columns:
            op.drop_column(SETTINGS, slug)
