"""The pieces a query is built from, and the helpers that make them.

A helper returns a `SearchTerm` rather than a formatted string because
every term renders twice: to the API's ``q`` parameter and to a SQLite
``WHERE`` fragment. The operator is what both renderers branch on, so
it is an enum member and not a shape.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from enum import (
    StrEnum,
    Enum,
)

if TYPE_CHECKING:
    from typing import Any
    from datetime import date


__all__ = (
    "SearchTerm",
    "startswith",
    "endswith",
    "contains",
    "between",
    "has_all",
    "none_of",
    "missing",
    "any_of",
    "exists",
    "before",
    "after",
    "exact",
    "gte",
    "lte",
    "gt",
    "lt",
)


class Op(StrEnum):
    """What a term asks of the field it is bound to."""

    EQ         = "eq"
    EXACT      = "exact"
    STARTSWITH = "startswith"
    ENDSWITH   = "endswith"
    CONTAINS   = "contains"
    GT         = "gt"
    GTE        = "gte"
    LT         = "lt"
    LTE        = "lte"
    BETWEEN    = "between"
    ANY_OF     = "any_of"
    NONE_OF    = "none_of"
    HAS_ALL    = "has_all"
    EXISTS     = "exists"
    MISSING    = "missing"

    AND = "and"


BOOLEAN = frozenset({Op.AND})
"""The one operator that combines nodes rather than compares a field.

A search names its fields, which is an AND, and nothing combines two
queries.
"""

MODE_STABLE = frozenset({
    Op.EXACT,
    Op.GT,
    Op.GTE,
    Op.LT,
    Op.LTE,
    Op.BETWEEN,
    Op.EXISTS,
    Op.MISSING,
    Op.ANY_OF,
    Op.NONE_OF,
    Op.HAS_ALL,
})
"""The comparisons whose two renderings ask the same question.

Ranges are range syntax on both sides, presence is presence on both, and
an exact match is ``!field:"v"`` against ``= ?``. `ANY_OF`, `NONE_OF`
and `HAS_ALL` are here for the opposite reason: they have no API form at
all, so a query carrying one has exactly one possible source and cannot
disagree with itself.

Every loose text comparison is missing. SQLite's ``LIKE`` folds case for
ASCII only, so nothing here can promise that ``contains("pokemon")``
means the same thing in both places; ``docs/queries.md`` records where
the two differ.
"""

LOCAL_ONLY = frozenset({
    Op.ANY_OF,
    Op.NONE_OF,
    Op.HAS_ALL,
})
"""Every form the API has no answer for, so the database is the only
source.

`SearchQuery.local_only` is the read of it, which lets a caller be told
before the walk starts rather than several frames into it.
"""


def is_mode_stable(term: SearchTerm) -> bool:
    """Return whether a term's two renderings are provably the same
    question.

    `Op.EQ` is the one answer that depends on the value: an enum member
    renders exact on both sides, while a bare `str` renders loose on
    both, and the two loose forms are not known to agree.
    """
    if term.op is Op.EQ:
        return bool(term.values) and all(
            isinstance(value, Enum) for value in term.values
        )
    return term.op in MODE_STABLE


@dataclass(frozen=True, slots=True)
class SearchTerm:
    """One condition, with no field bound to it yet.

    Attributes
    ----------
    op : `Op`
        The comparison asked for.
    values : `tuple[Any, ...]`
        The operands, in the order the helper took them. Empty for
        `Op.EXISTS` and `Op.MISSING` and two for `Op.BETWEEN`.
        Collection operators retain all supplied operands.
    """

    op: Op
    values: tuple[Any, ...] = ()


@dataclass(frozen=True, slots=True)
class Field:
    """A field path resolved against the model being searched.

    Attributes
    ----------
    path : `tuple[str, ...]`
        The dotted key, split. ``("expansion", "id")``.
    annotation : `Any`
        The leaf field's own annotation, with one level of `list[...]`
        and ``| None`` removed. An enum class where the vocabulary is
        closed, which is what makes a foreign member detectable.
    list_at : `int` | `None`
        The index in `path` of the segment the API sends as a list, or
        `None` where the whole path is scalar. ``len(path) - 1`` is a
        list of scalars; anything lower is a list of sub-models.
    """

    path: tuple[str, ...]
    annotation: Any
    list_at: int | None = None

    @property
    def name(self) -> str:
        """Return the dotted field path used by the API."""
        return ".".join(self.path)


@dataclass(frozen=True, slots=True)
class Clause:
    """One field and the term asked of it."""

    field: Field
    term: SearchTerm


@dataclass(frozen=True, slots=True)
class Group:
    """Combine clauses and nested groups with `Op.AND`."""

    op: Op
    children: tuple[Node, ...]


type Node = Clause | Group
"""Either end of the clause tree, which both renderers walk."""


# Text

def exact(value: str) -> SearchTerm:
    """Match the field's whole value, and nothing it is a part of.

    A bare `str` renders loose on both sides, so
    ``expansion.id="base1"`` also matches ``base10``. This is the way to
    the exact form for a value no enum closes.
    """
    return SearchTerm(Op.EXACT, (value,))


def startswith(value: str) -> SearchTerm:
    """Match values beginning with `value`."""
    return SearchTerm(Op.STARTSWITH, (value,))


def endswith(value: str) -> SearchTerm:
    """Match values ending with `value`."""
    return SearchTerm(Op.ENDSWITH, (value,))


def contains(value: str) -> SearchTerm:
    """Match values holding `value` anywhere."""
    return SearchTerm(Op.CONTAINS, (value,))


# Numbers

def gt(value: Any) -> SearchTerm:
    """Match values above `value`, exclusive."""
    return SearchTerm(Op.GT, (value,))


def gte(value: Any) -> SearchTerm:
    """Match values at or above `value`."""
    return SearchTerm(Op.GTE, (value,))


def lt(value: Any) -> SearchTerm:
    """Match values below `value`, exclusive."""
    return SearchTerm(Op.LT, (value,))


def lte(value: Any) -> SearchTerm:
    """Match values at or below `value`."""
    return SearchTerm(Op.LTE, (value,))


def between(low: Any, high: Any) -> SearchTerm:
    """Match values from `low` to `high`, both included."""
    return SearchTerm(Op.BETWEEN, (low, high))


# Dates

def after(value: date) -> SearchTerm:
    """Match dates later than `value`."""
    return SearchTerm(Op.GT, (value,))


def before(value: date) -> SearchTerm:
    """Match dates earlier than `value`."""
    return SearchTerm(Op.LT, (value,))


# Collections

def any_of(*values: Any) -> SearchTerm:
    """Match any one of `values`.

    On a field the API sends as a list, a match on one member is a match
    on the record.

    Notes
    -----
    The API has no form for this, so a query carrying it is answered
    from the database whatever source was asked for.
    """
    return SearchTerm(Op.ANY_OF, values)


def none_of(*values: Any) -> SearchTerm:
    """Match records holding none of `values`.

    Notes
    -----
    The API has no form for this, so a query carrying it is answered
    from the database whatever source was asked for.
    """
    return SearchTerm(Op.NONE_OF, values)


def has_all(*values: Any) -> SearchTerm:
    """Match records whose list field holds every one of `values`.

    The counterpart to `any_of`, which matches on one member.

    Notes
    -----
    The API has no form for this, so a query carrying it is answered
    from the database whatever source was asked for.
    """
    return SearchTerm(Op.HAS_ALL, values)


# Presence

def exists() -> SearchTerm:
    """Match records where the field carries a value."""
    return SearchTerm(Op.EXISTS)


def missing() -> SearchTerm:
    """Match records where the field is empty.

    A list field counts as empty when it is absent, `null` or ``[]``.
    """
    return SearchTerm(Op.MISSING)


def term(value: Any) -> SearchTerm:
    """Keep a search term or wrap a bare value in an `Op.EQ` term."""
    return value if isinstance(value, SearchTerm) else SearchTerm(Op.EQ, (value,))

