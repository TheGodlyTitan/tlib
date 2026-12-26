"""The clause tree as a SQLite ``WHERE`` fragment over a stored payload.

Every value is bound. Only field paths are written into the statement, and
those were resolved against the model's fields.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date
from enum import Enum
import json

from .clause import Clause
from .kind import Kind
from .op import Op
from .operands import ESCAPES, is_loose

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Iterable
    from .field import Field
    from .group import Node


__all__ = (
    "to_where",
)


NUMBER = "CAST({} AS NUMERIC)"
"""An operand cast to a number.

SQLite then reads text on the other side as a number too, but only if all of
it is one, and orders any other text above every number.
"""

INFINITY = NUMBER.format("'9e999'")

UTC = "strftime('%Y-%m-%d %H:%M:%f', {})"
"""A date or time as UTC text that sorts, to the millisecond."""

DAY = "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*'"
"""The `GLOB` pattern of a date, with or without a time."""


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

    subject, iterator = subject_of(field, column)

    if op is Op.HAS_ALL:
        parts = [
            (every(field.kind, subject, iterator, group), bind)
            for group, bind in grouped(values)
        ]
        return (
            "(" + " AND ".join(sql for sql, _ in parts) + ")",
            [bind for _, bind in parts],
        )

    sql, binds = compare(field.kind, subject, op, values)
    # `EXISTS` is false where a comparison with an empty field is `NULL`, so
    # its negation matches that field.
    held = within(iterator, sql)
    return f"NOT {held}" if op is Op.NONE_OF else held, binds


def compare(
    kind:    Kind,
    subject: str,
    op:      Op,
    values:  tuple[Any, ...],
) -> tuple[str, list[Any]]:
    """Return one operator as a comparison against `subject`."""
    match op:
        case Op.EQ if is_loose(values[0]):
            return like(kind, subject, values[0], "%{}%")
        case Op.EQ | Op.EXACT:
            return ordered(kind, subject, "=", values[0])
        case Op.STARTSWITH:
            return like(kind, subject, values[0], "{}%")
        case Op.ENDSWITH:
            return like(kind, subject, values[0], "%{}")
        case Op.CONTAINS:
            return like(kind, subject, values[0], "%{}%")
        case Op.GT:
            return ordered(kind, subject, ">", values[0])
        case Op.GTE:
            return ordered(kind, subject, ">=", values[0])
        case Op.LT:
            return ordered(kind, subject, "<", values[0])
        case Op.LTE:
            return ordered(kind, subject, "<=", values[0])
        case Op.BETWEEN:
            low, low_binds   = ordered(kind, subject, ">=", values[0])
            high, high_binds = ordered(kind, subject, "<=", values[1])
            return f"{low} AND {high}", low_binds + high_binds
        case Op.ANY_OF | Op.NONE_OF:
            return any_of(kind, subject, values)

    raise AssertionError(f"no SQL form for {op}")


def ordered(
    kind: Kind, subject: str, sign: str, value: Any,
) -> tuple[str, list[Any]]:
    """Return a comparison of whole values, numbers with numbers and dates
    with dates.
    """
    left, right = sides(kind, subject, "?", value)
    sql         = f"{left} {sign} {right}"
    if is_number(value):
        sql = f"({sql} AND {left} < {INFINITY})"
    return sql, [bind_value(value)]


def any_of(
    kind: Kind, subject: str, values: tuple[Any, ...],
) -> tuple[str, list[Any]]:
    """Return whether the subject equals a value, or holds one that is loose
    text.
    """
    patterns = [pattern(kind, v, "%{}%") for v in values if is_loose(v)]
    binds    = [json.dumps(patterns)]
    parts    = [
        f"EXISTS (SELECT 1 FROM json_each(?) AS asked "
        f"WHERE {text_of(kind, subject)} LIKE asked.value ESCAPE '\\')",
    ]
    for sample, bind in grouped(v for v in values if not is_loose(v)):
        left, right = sides(kind, subject, "value", sample)
        parts.append(f"{left} IN (SELECT {right} FROM json_each(?))")
        binds.append(bind)
    return "(" + " OR ".join(parts) + ")", binds


def every(
    kind: Kind, subject: str, iterator: str | None, sample: Any,
) -> str:
    """Return whether each value of a bound array equals the subject, or one
    member of the list it iterates.

    Parameters
    ----------
    sample : `Any`
        One of the values, which all compare the same way.
    """
    left, right = sides(kind, subject, "asked.value", sample)
    held        = within(iterator, f"{left} = {right}")
    return (
        f"NOT EXISTS (SELECT 1 FROM json_each(?) AS asked WHERE NOT {held})"
    )


def within(iterator: str | None, sql: str) -> str:
    """Return whether the condition holds for any row of `iterator`, or by
    itself where there is none.
    """
    source = "" if iterator is None else f" FROM {iterator}"
    return f"EXISTS (SELECT 1{source} WHERE {sql})"


def grouped(values: Iterable[Any]) -> list[tuple[Any, str]]:
    """Return the values as JSON arrays, one for each way of comparing.

    A statement holds a limited number of values, but any size of array.

    Returns
    -------
    `list[tuple[Any, str]]`
        One value of each group, and the group's array.
    """
    groups: dict[tuple[bool, bool], list[Any]] = {}
    for value in values:
        key = (is_number(value), isinstance(value, date))
        groups.setdefault(key, []).append(value)
    return [
        (group[0], json.dumps([bind_value(value) for value in group]))
        for group in groups.values()
    ]


def sides(
    kind: Kind, subject: str, operand: str, value: Any,
) -> tuple[str, str]:
    """Return both sides of a comparison, wrapped as the value's type calls
    for.

    Parameters
    ----------
    operand : `str`
        The SQL that `value` is read from.
    """
    if isinstance(value, date):
        return moment(subject), UTC.format(operand)
    if is_number(value):
        if kind in (Kind.DATE, Kind.MOMENT):
            # The cast stops at the first separator, which leaves the year.
            subject = f"CAST({subject} AS INTEGER)"
        return subject, NUMBER.format(operand)
    return subject, operand


def moment(subject: str) -> str:
    """Return the subject's date or time as UTC text that sorts, or `NULL`
    where it is neither.
    """
    dashed = f"REPLACE({subject}, '/', '-')"
    return f"CASE WHEN {dashed} GLOB {DAY} THEN {UTC.format(dashed)} END"


def text_of(kind: Kind, subject: str) -> str:
    """Return the subject as text is compared with it.

    The API sends dates with either ``/`` or ``-``.
    """
    if kind in (Kind.DATE, Kind.MOMENT):
        return f"REPLACE({subject}, '/', '-')"
    return subject


def like(
    kind: Kind, subject: str, value: Any, form: str,
) -> tuple[str, list[Any]]:
    """Build a LIKE predicate with its escaped, bound pattern."""
    return (
        f"{text_of(kind, subject)} LIKE ? ESCAPE '\\'",
        [pattern(kind, value, form)],
    )


def pattern(kind: Kind, value: Any, form: str) -> str:
    """Return the value escaped and set between the wildcards of `form`."""
    written = text(value)
    if kind in (Kind.DATE, Kind.MOMENT):
        written = written.replace("/", "-")
    return form.format(written.translate(ESCAPES))


def is_number(value: Any) -> bool:
    """Return whether the value compares as a number, as a boolean does."""
    return isinstance(value, (int, float))


def presence(field: Field, column: str, *, present: bool) -> str:
    """Return whether the field carries anything, as SQL.

    A list field is empty when it is absent, `null` or ``[]``, and one bare
    string is a list of one: the stored payload is as the API sent it.
    """
    subject, iterator = subject_of(field, column)

    if iterator is None:
        return f"{subject} IS NOT NULL" if present else f"{subject} IS NULL"

    held = within(iterator, f"{subject} IS NOT NULL")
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

    path     = ".".join(field.path[:crossed + 1])
    iterator = f"json_each({column}, '$.{path}') AS member"
    subject  = extract_path("member.value", field.path[crossed + 1:])
    return subject, iterator


def extract_path(source: str, path: tuple[str, ...]) -> str:
    """Return a JSON path read out of `source`, or `source` for no path."""
    if not path:
        return source
    return f"json_extract({source}, '$.{".".join(path)}')"


def text(value: Any) -> str:
    """Convert a value or ISO date to text for LIKE matching."""
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def bind_value(value: Any) -> Any:
    """Return a value as SQLite takes it."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, date):
        return value.isoformat()
    return value
