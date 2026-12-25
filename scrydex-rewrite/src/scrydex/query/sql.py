"""The clause tree as a SQLite ``WHERE`` fragment over a stored payload.

Every value is bound. Only field paths are written into the statement, and
those were resolved against the model's fields.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date, datetime
from enum import Enum

from .clause import Clause
from .op import Op
from .search_term import SearchTerm

if TYPE_CHECKING:
    from typing import Any
    from .field import Field
    from .group import Node


__all__ = (
    "to_where",
)


ESCAPES = str.maketrans({"\\": r"\\", "%": r"\%", "_": r"\_"})
"""`LIKE`'s two wildcards, and the backslash that escapes them."""


def to_where(node: Node, column: str = "data") -> tuple[str, list[Any]]:
    """Compile the clause tree to SQL with bound values.

    Parameters
    ----------
    column : `str`
        The column holding the payload, qualified as the statement spells
        it, such as ``"entity.data"``.

    Returns
    -------
    `tuple[str, list[Any]]`
        The fragment, and one value per ``?`` in the order they appear.
    """
    if isinstance(node, Clause):
        return render_clause(node, column)

    rendered = [to_where(child, column) for child in node.children]

    # Sorted, so two equal queries compile to one statement.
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
        # `NOT EXISTS` covers an absent and an empty list. A scalar needs its
        # own `NULL` allowance, because `NOT (NULL LIKE ?)` is `NULL`.
        if field.list_at is not None:
            return f"NOT ({matched})", binds
        subject, _ = subject_of(field, column)
        return f"({subject} IS NULL OR NOT ({matched}))", binds

    if op is Op.HAS_ALL:
        # `json_each` answers for one member at a time, so there is one
        # membership test per value.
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

    An enum member matches exactly and a bare `str` loosely, as in the API's
    syntax.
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

    A list field is empty when it is absent, `null` or ``[]``: the stored
    payload is as the API sent it.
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
        The subject expression, and the table-valued function the comparison
        runs inside, which is `None` where the whole path is scalar.
    """
    crossed = field.list_at
    if crossed is None:
        return extract_path(column, field.path), None

    iterator = f"json_each({column}, '$.{".".join(field.path[:crossed + 1])}')"
    tail     = field.path[crossed + 1:]
    subject  = "value" if not tail else extract_path("value", tail)
    return subject, iterator


def extract_path(source: str, path: tuple[str, ...]) -> str:
    """Return a JSON path read out of `source`, or `source` for no path."""
    if not path:
        return source
    return f"json_extract({source}, '$.{".".join(path)}')"


def cast(subject: str, values: tuple[Any, ...]) -> str:
    """Return the subject wrapped to compare with the operands.

    Numbers can be stored as text, and dates with either ``/`` or ``-``.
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
