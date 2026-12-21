from __future__ import annotations
from typing import TYPE_CHECKING

import sqlalchemy as sa

from database.models import Base

if TYPE_CHECKING:
    from typing import Any, Iterable
    from database.types import AsyncSession


__all__ = (
    "persist",
    "as_fields",
    "ids",
    "BARE_DELETE_ACTIONS",
    "bare_action_metadata",
)


# The foreign keys that reached the database without the `ON DELETE`
# action their model declares, mapped to that action. `create_all` built
# these tables before the actions were added to the models, and it never
# alters a table that already exists.
#
# `NO ACTION` — the fallback when there is no clause — still blocks a
# parent delete, so the RESTRICT entries behaved correctly by accident.
# `copies.player_id` did not: with its CASCADE missing, deleting a player
# failed instead of taking their copies with it.
BARE_DELETE_ACTIONS = {
    ("expansions", "series_id"):    "RESTRICT",
    ("sets",       "expansion_id"): "RESTRICT",
    ("cards",      "set_id"):       "RESTRICT",
    ("prints",     "card_id"):      "RESTRICT",
    ("copies",     "player_id"):    "CASCADE",
}


def bare_action_metadata(*targets: tuple[str, str]) -> sa.MetaData:
    """
    A copy of `Base.metadata` with the `ON DELETE` action stripped from
    each named `(table, column)` foreign key.

    This is how the old `create_all` left the database, and the only way
    to get back there — a foreign key's action cannot be altered in
    place, so the schema has to be built without it from the start.

    Parameters
    ----------
    *targets : `tuple[str, str]`
        The `(table, column)` foreign keys to strip.

    Returns
    -------
    `sa.MetaData`
        A detached copy of the full schema, ready to `create_all`.
    """
    metadata = sa.MetaData()
    for table in Base.metadata.tables.values():
        table.to_metadata(metadata)

    wanted: dict[str, set[str]] = {}
    for table_name, column in targets:
        wanted.setdefault(table_name, set()).add(column)

    for table_name, columns in wanted.items():
        for constraint in metadata.tables[table_name].foreign_key_constraints:
            if {column.name for column in constraint.columns} & columns:
                constraint.ondelete = None

    return metadata

# Columns every soft-deletable, timestamped model carries. They are
# populated by the database (server_default / onupdate) or by the
# repository's own delete path — never by a caller creating a row — so
# `as_fields` drops them rather than round-tripping NULLs back into
# NOT NULL columns.
_MANAGED_COLUMNS = frozenset({"created_at", "updated_at", "deleted_at"})


async def persist(session: AsyncSession, *rows) -> None:
    """
    Add one or more rows to the session and flush.

    Parameters
    ----------
    session : `AsyncSession`
        The session to add the rows to.
    *rows
        Unpersisted model instances.
    """
    session.add_all(rows)
    await session.flush()


def as_fields(model, *, exclude: Iterable[str] = ()) -> dict[str, Any]:
    """
    Extract a model's column values as a plain dict, suitable for
    passing as **kwargs to a `create_*` / `update_*` repository method.

    Database-managed columns (`created_at`, `updated_at`, `deleted_at`)
    are always dropped — on an unpersisted instance they read back as
    None, and forwarding that None would override the column's own
    server default.

    Parameters
    ----------
    model
        A SQLAlchemy model instance, persisted or not.
    exclude : `Iterable[str]`
        Additional column names to drop.

    Returns
    -------
    `dict[str, Any]`
        Column name to value.
    """
    dropped = _MANAGED_COLUMNS | set(exclude)
    return {
        column.name: getattr(model, column.name)
        for column in model.__table__.columns
        if column.name not in dropped
    }


def ids(rows: Iterable) -> set:
    """
    Collect the `id` of every row in `rows`.

    Filter assertions read as a set comparison rather than a loop, so a
    failure shows exactly which rows leaked in or went missing.

    Parameters
    ----------
    rows : `Iterable`
        Model instances carrying an `id` attribute.

    Returns
    -------
    `set`
        The IDs.
    """
    return {row.id for row in rows}
