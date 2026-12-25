"""The helpers that make search terms."""
from __future__ import annotations
from typing import TYPE_CHECKING

from .op import Op
from .search_term import SearchTerm

if TYPE_CHECKING:
    from typing import Any
    from datetime import date


__all__ = (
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


# Text

def exact(value: str) -> SearchTerm:
    """Match the field's whole value, and nothing it is a part of."""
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
    """Match any one of `values`, or one member of a list field.

    The API has no form for this, so only the database answers it.
    """
    return SearchTerm(Op.ANY_OF, values)


def none_of(*values: Any) -> SearchTerm:
    """Match records holding none of `values`.

    The API has no form for this, so only the database answers it.
    """
    return SearchTerm(Op.NONE_OF, values)


def has_all(*values: Any) -> SearchTerm:
    """Match records whose list field holds every one of `values`.

    The API has no form for this, so only the database answers it.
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
    if isinstance(value, SearchTerm):
        return value
    return SearchTerm(Op.EQ, (value,))
