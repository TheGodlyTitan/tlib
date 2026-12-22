"""Entity rows: a paid-for response, projected into addressable rows.

docs/reference/cache.md "Entity rows" is the specification. A record that
arrived inside a collection page is addressable only by that page's key,
which is why a seeded cache can hold sixteen thousand cards and serve none
of them to ``get()``. An entity row is the index that fixes it: one row per
record, keyed by the record's own id, carrying real columns for the fields
something filters or sorts on and the whole of the rest as JSON.

Nothing here knows a domain field. A model declares its own projection —
the table, the key, the columns, the references worth lifting out and the
indexes worth building — and this module reads those declarations and the
raw payload, and nothing else. That is what lets the cache store a Pokémon
card by its id while importing nothing but ``errors``.

Projection runs on the *raw* body, before anything has tried to validate
it, because that is when the cache writes. A record this cannot read is
skipped rather than raised on: the response was still paid for, and the
record row keeps it whole.
"""

from __future__ import annotations

import json
from typing import Any, Iterator, NamedTuple

__all__ = (
    "API_VERSION",
    "FETCHED_AT",
    "PAYLOAD",
    "SOURCE_KEY",
    "EntityRow",
    "Projection",
    "columns",
    "declared",
    "project",
    "reassemble",
    "schema",
)

# The four columns every entity table carries beside the declared ones.
# ``api_version`` is part of the primary key rather than a plain column:
# without it two API versions of one record collide on one row, which is
# the same collision the version segment keeps out of the cache key.
API_VERSION = "api_version"
PAYLOAD = "payload"
FETCHED_AT = "fetched_at"
SOURCE_KEY = "source_key"


class EntityRow(NamedTuple):
    """One row, ready to upsert. ``columns`` and ``values`` line up."""

    table: str
    columns: tuple[str, ...]
    values: tuple[Any, ...]


class Projection(NamedTuple):
    """What one model declares about its table, read off the class.

    ``references`` maps a field of the record to the column that replaces
    it and the model that owns the table it moves to — the mechanism that
    stores an expansion once instead of once per card.
    """

    model: type[Any]
    table: str
    key: tuple[str, ...]
    fields: tuple[str, ...]
    references: dict[str, tuple[str, type[Any]]]
    indexes: tuple[str, ...]


def declared(model: type[Any]) -> Projection | None:
    """A model's projection, or ``None`` if it declares none.

    A model without ``__table__`` is read whole with its parent or arrives
    one record per request, and either way an entity table would buy it
    nothing. Most models are in that position and declare nothing.
    """
    table = getattr(model, "__table__", None)
    if not table:
        return None
    return Projection(
        model,
        str(table),
        tuple(getattr(model, "__key__", ("id",))),
        tuple(getattr(model, "__columns__", ())),
        dict(getattr(model, "__references__", {})),
        tuple(getattr(model, "__indexes__", ())),
    )


def columns(projection: Projection) -> tuple[str, ...]:
    """Every column of the table, in the order the DDL declares them."""
    return (
        *projection.key,
        *projection.fields,
        *(column for column, _ in projection.references.values()),
        API_VERSION,
        PAYLOAD,
        FETCHED_AT,
        SOURCE_KEY,
    )


def reachable(model: type[Any]) -> Iterator[Projection]:
    """A model's own projection and every one its references reach."""
    projection = declared(model)
    if projection is None:
        return
    yield projection
    for _, referenced in projection.references.values():
        yield from reachable(referenced)


def schema(model: type[Any]) -> list[str]:
    """The DDL for every table a model projects into, references included.

    No column types. A declared type in SQLite is an affinity, and an
    affinity is a silent conversion: ``expansion_sort_order`` under a TEXT
    column sorts as text, so "10" comes before "2". A column declared with
    no type stores exactly what it was given.

    The names interpolated here are the SDK's own declarations, never
    caller data — there is no request parameter and no identifier anywhere
    in a table or column name.
    """
    statements = []
    for projection in reachable(model):
        body = ", ".join(columns(projection))
        key = ", ".join((*projection.key, API_VERSION))
        statements.append(
            f"CREATE TABLE IF NOT EXISTS {projection.table} "
            f"({body}, PRIMARY KEY ({key}))"
        )
        statements += [
            f"CREATE INDEX IF NOT EXISTS {projection.table}_{column} "
            f"ON {projection.table} ({column})"
            for column in projection.indexes
        ]
    return statements


def project(
    model: type[Any],
    payload: Any,
    *,
    source_key: str,
    api_version: str,
    fetched_at: float,
) -> list[EntityRow]:
    """Every entity row a response implies — the records' and their references'.

    A page yields a row per record it carries; a single-record response
    yields one. Both go down the same path, because a card is a card
    whichever response delivered it, and that is the whole point.
    """
    projection = declared(model)
    if projection is None:
        return []
    body = payload.get("data") if isinstance(payload, dict) else None
    records = body if isinstance(body, list) else [body]
    rows: list[EntityRow] = []
    for record in records:
        if isinstance(record, dict):
            _project(projection, record, source_key, api_version, fetched_at, rows)
    return rows


def _project(
    projection: Projection,
    record: dict[str, Any],
    source_key: str,
    api_version: str,
    fetched_at: float,
    rows: list[EntityRow],
) -> str | None:
    """One record, appending its row and its references'. Its id, or ``None``."""
    identity = _identity(projection, record)
    if identity is None:
        return None
    references = []
    for field, (_, referenced) in projection.references.items():
        block = record.get(field)
        inner = declared(referenced)
        reference = None
        if isinstance(block, dict) and inner is not None:
            reference = _project(
                inner, block, source_key, api_version, fetched_at, rows
            )
        references.append(reference)
    # The payload is the record minus the blocks that moved to their own
    # table, and plus nothing. Every field the API sent survives, including
    # the ones no model declares, which is what makes a reassembled record
    # equal to the one the page carried.
    rest = {
        name: value
        for name, value in record.items()
        if name not in projection.references
    }
    rows.append(
        EntityRow(
            projection.table,
            columns(projection),
            (
                *identity,
                *(record.get(name) for name in projection.fields),
                *references,
                api_version,
                json.dumps(rest),
                fetched_at,
                source_key,
            ),
        )
    )
    return identity[0]


def _identity(
    projection: Projection, record: dict[str, Any]
) -> tuple[str, ...] | None:
    """The key values, or ``None`` for a record with no identity at all.

    SQLite permits NULL in a primary key and treats two NULLs as different
    rows, so a missing language code would write a new row on every
    refresh instead of replacing one. An absent key value after the first
    is stored as the empty string; an absent *first* one means there is
    nothing to address the record by, and it is skipped.
    """
    values = []
    for position, name in enumerate(projection.key):
        value = record.get(name)
        if value is None or value == "":
            if position == 0:
                return None
            value = ""
        values.append(str(value))
    return tuple(values)


def reassemble(payload: str, references: dict[str, Any]) -> dict[str, Any]:
    """The record as the API sent it: the payload with its references back in.

    Handed to ``model_validate`` exactly as the page's own copy would have
    been, so there is one validation path and one model however the record
    was reached.
    """
    record: dict[str, Any] = json.loads(payload)
    record.update(references)
    return record
