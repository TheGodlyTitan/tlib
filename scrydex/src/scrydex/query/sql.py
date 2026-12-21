"""The clause tree as a SQLite ``WHERE`` fragment over a stored payload.

Entity rows hold one JSON payload each, so a local search reads any
field of a stored card with the JSON1 functions and needs no column, no
index and no migration.

Every value a caller supplies is bound. The only text interpolated into
a statement is a field path, and a path reaches here only after
`SearchQuery` resolved it against `model_fields`, so the set of possible
interpolations is closed by the models.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    date,
)
from enum import Enum

from .terms import (
    SearchTerm,
    Clause,
    Op,
)

if TYPE_CHECKING:
    from typing import Any

    from .terms import (
        Field,
        Node,
    )


__all__ = (
    "to_where",
)


ESCAPES = str.maketrans({"\\": r"\\", "%": r"\%", "_": r"\_"})
"""`LIKE`'s two wildcards, and the backslash that escapes them."""


def to_where(node: Node, column: str = "data") -> tuple[str, list[Any]]:
    """Compile the clause tree to SQL with bound values.

    Every comparison the query surface exposes has a local form, so
    nothing here refuses a tree the `SearchQuery` constructor accepted.

    Parameters
    ----------
    column : `str`
        The column holding the payload, qualified as the statement
        spells it, such as ``"cards.data"`` where the table is aliased.

    Returns
    -------
    `tuple[str, list[Any]]`
        The fragment, and one value per ``?`` in the order they appear.
    """
    return render(node, column)


def render(node: Node, column: str) -> tuple[str, list[Any]]:
    """Render a clause or an AND group with stable bind ordering."""
    if isinstance(node, Clause):
        return render_clause(node, column)

    rendered = [render(child, column) for child in node.children]

    # Sorted for the same reason the Lucene renderer sorts: two equal
    # queries built in different orders compile to one statement. A
    # group is an AND, the only one a tree can carry.
    rendered.sort(key=lambda pair: pair[0])
    return (
        "(" + " AND ".join(sql for sql, _ in rendered) + ")",
        [bind for _, binds in rendered for bind in binds],
    )


def render_clause(clause: Clause, column: str) -> tuple[str, list[Any]]:
    """Compile a field comparison with JSON list membership rules."""
    field, op, values = clause.field, clause.term.op, clause.term.values

    if op in (Op.EXISTS, Op.MISSING):
        return presence(field, column, present=op is Op.EXISTS), []

    if op is Op.NONE_OF:
        matched, binds = render_clause(
            Clause(field, SearchTerm(Op.ANY_OF, values)), column,
        )
        # A list holds none of them when no member matches, which
        # `NOT EXISTS` already says for an absent and an empty list
        # alike. A scalar needs its own `NULL` allowance, because
        # `NOT (NULL LIKE ?)` is `NULL` and would drop the row.
        if field.list_at is not None:
            return f"NOT ({matched})", binds
        subject, _ = subject_of(field, column)
        return f"({subject} IS NULL OR NOT ({matched}))", binds

    if op is Op.HAS_ALL:
        # One membership test per value, ANDed: `json_each` answers for
        # one member at a time, so "holds every one of these" is as many
        # EXISTS as there are values. A scalar field compiles to the
        # same shape and answers `False` for two values, which is the
        # truth -- a scalar holds one thing.
        parts = [
            render_clause(Clause(field, SearchTerm(Op.EXACT, (value,))), column)
            for value in values
        ]
        return (
            "(" + " AND ".join(sql for sql, _ in parts) + ")",
            [bind for _, binds in parts for bind in binds],
        )

    subject, iterator = subject_of(field, column)
    sql, binds = compare(cast(subject, values), op, values)

    if iterator is None:
        return sql, binds
    return f"EXISTS (SELECT 1 FROM {iterator} WHERE {sql})", binds


def compare(
    subject: str,
    op:      Op,
    values:  tuple[Any, ...],
) -> tuple[str, list[Any]]:
    """Return one operator as a comparison against `subject`."""
    match op:
        case Op.EQ:
            return equals(subject, values[0])
        case Op.EXACT:
            # Exact terms compare plain strings with scalar equality.
            return f"{subject} = ?", [bind_value(values[0])]
        case Op.STARTSWITH:
            return like(subject, values[0], "{}%")
        case Op.ENDSWITH:
            return like(subject, values[0], "%{}")
        case Op.CONTAINS:
            return like(subject, values[0], "%{}%")
        case Op.GT:
            return f"{subject} > ?", [bind_value(values[0])]
        case Op.GTE:
            return f"{subject} >= ?", [bind_value(values[0])]
        case Op.LT:
            return f"{subject} < ?", [bind_value(values[0])]
        case Op.LTE:
            return f"{subject} <= ?", [bind_value(values[0])]
        case Op.BETWEEN:
            low, high = values
            return (
                f"{subject} >= ? AND {subject} <= ?",
                [bind_value(low), bind_value(high)],
            )
        case Op.ANY_OF:
            parts = [equals(subject, value) for value in values]
            return (
                "(" + " OR ".join(sql for sql, _ in parts) + ")",
                [bind for _, binds in parts for bind in binds],
            )

    raise AssertionError(f"no SQL form for {op}")


def equals(subject: str, value: Any) -> tuple[str, list[Any]]:
    """Return one value as the comparison its type calls for.

    An enum member is a closed vocabulary, so it matches exactly, and a
    bare `str` matches loosely, which is what the same value renders to
    in the API's own syntax.
    """
    if isinstance(value, str) and not isinstance(value, Enum):
        return like(subject, value, "%{}%")
    return f"{subject} = ?", [bind_value(value)]


def like(subject: str, value: Any, pattern: str) -> tuple[str, list[Any]]:
    """Build a LIKE predicate with its escaped, bound pattern."""
    bind = pattern.format(text(value).translate(ESCAPES))
    return f"{subject} LIKE ? ESCAPE '\\'", [bind]


def presence(field: Field, column: str, *, present: bool) -> str:
    """Return whether the field carries anything, as SQL.

    A list field is empty when it is absent, `null` or ``[]``: the API
    sends all three, and `ListOrEmpty` normalises the middle one only on
    validation, which is after the payload was stored.
    """
    subject, iterator = subject_of(field, column)

    if iterator is None:
        return f"{subject} IS NOT NULL" if present else f"{subject} IS NULL"

    if field.list_at == len(field.path) - 1:
        extract = extract_path(column, field.path)
        length  = f"json_array_length({extract})"
        if present:
            return f"{length} > 0"
        return f"({extract} IS NULL OR {length} = 0)"

    held = f"EXISTS (SELECT 1 FROM {iterator} WHERE {subject} IS NOT NULL)"
    return held if present else f"NOT {held}"


def subject_of(field: Field, column: str) -> tuple[str, str | None]:
    """Return the expression a comparison is made against, and what it
    iterates.

    Returns
    -------
    `tuple[str, str | None]`
        The subject expression, and the table-valued function the
        comparison has to run inside. The second is `None` where the
        whole path is scalar.
    """
    crossed = field.list_at
    if crossed is None:
        return extract_path(column, field.path), None

    iterator = f"json_each({column}, '$.{".".join(field.path[:crossed + 1])}')"
    tail     = field.path[crossed + 1:]
    # The list's own members where the path ends on it, a field of each
    # member where it reaches through.
    subject = "value" if not tail else extract_path("value", tail)
    return subject, iterator


def extract_path(source: str, path: tuple[str, ...]) -> str:
    """Return a JSON path read out of `source`.

    An empty `path` is the whole document, which ``json_each`` takes as
    its one argument.
    """
    if not path:
        return source
    return f"json_extract({source}, '$.{".".join(path)}')"


def cast(subject: str, values: tuple[Any, ...]) -> str:
    """Return the subject wrapped in whatever makes the operands
    comparable to it.

    Two shapes need it. Numbers arrive as text on fields the API sends
    as text, so a range over one would compare as text and ``"90"`` is
    above ``"130"``. Dates arrive with either separator, and because
    ``/`` sorts above ``-``, comparing them as text puts January after
    December.
    """
    if any(isinstance(value, (date, datetime)) for value in values):
        return f"REPLACE({subject}, '/', '-')"
    if any(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        for value in values
    ):
        return f"CAST({subject} AS REAL)"
    return subject


def text(value: Any) -> str:
    """Convert an enum value or ISO date to text for LIKE matching."""
    if isinstance(value, Enum):
        return str(value.value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def bind_value(value: Any) -> Any:
    """Return a value as SQLite takes it."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value
