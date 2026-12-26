"""Reading a term's values as the type of the field they are compared with.

Both renderers take what comes out, so the API and the database are asked the
same question.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date, datetime, time
from enum import Enum
from math import isfinite
import re

from scrydex.errors import QueryError

from .kind import Kind
from .op import LOOSE, RANGE, WILDCARD
from .search_term import SearchTerm

if TYPE_CHECKING:
    from typing import Any
    from .field import Field


__all__ = (
    "read_operands",
    "is_loose",
    "ESCAPES",
    "suits",
)


# Bounded, because Python refuses to read an integer of thousands of digits.
NUMBER = re.compile(r"[+-]?[0-9]{1,100}(\.[0-9]+)?")
DAY    = re.compile(r"[0-9]{4}([-/])[0-9]{2}\1[0-9]{2}")

BOOLEANS = {"true": True, "false": False}

INTEGERS = range(-(2**63), 2**63)
"""The integers SQLite holds."""

LONGEST_PATTERN = 50_000
"""The bytes SQLite takes in a `LIKE` pattern."""

ESCAPES = str.maketrans({"\\": r"\\", "%": r"\%", "_": r"\_"})
"""`LIKE`'s two wildcards, and the backslash that escapes them."""


def read_operands(field: Field, asked: SearchTerm) -> SearchTerm:
    """Return the term with its values as the field's own type.

    Text that does not spell a value of that type is kept as text, except in a
    range.

    Raises
    ------
    `QueryError`
        If a value is of a type neither renderer can write, holds what
        neither source can store, or is not a number or a date in a range. If
        text matched loosely is empty, or too long for SQLite.
    """
    return SearchTerm(
        asked.op,
        tuple(read(field, asked, value) for value in asked.values),
    )


def read(field: Field, asked: SearchTerm, value: Any) -> Any:
    """Return one value as the field's own type, or raise why it cannot be
    used.
    """
    reason = refusal(value)
    if reason is None:
        found = convert(field.kind, asked, value)
        if asked.op in RANGE and isinstance(found, (str, bool, Enum)):
            reason = f"{asked.op}() takes a number or a date"
        elif asked.op in LOOSE and is_loose(found):
            reason = loose_refusal(found)
        else:
            reason = refusal(found)
        if reason is None:
            return found
    raise QueryError(reason, field=field.name, value=value)


def refusal(value: Any) -> str | None:
    """Return why neither source can take the value, or `None`."""
    if isinstance(value, Enum):
        value = value.value
    if isinstance(value, str):
        if "\0" in value:
            return "text with a NUL character cannot be searched for"
        if any("\ud800" <= char <= "\udfff" for char in value):
            return "text with a lone surrogate is not valid Unicode"
        return None
    if isinstance(value, int):
        if value not in INTEGERS:
            return "the number is too large to compare against"
        return None
    if isinstance(value, float):
        return None if isfinite(value) else f"{value} is not a number"
    if isinstance(value, date):
        return None
    return (
        f"a {type(value).__name__} is not a value a search can compare "
        f"against; any_of, none_of and has_all take several values"
    )


def loose_refusal(text: str) -> str | None:
    """Return why the text cannot be matched loosely, or `None`."""
    if not text:
        return (
            "empty text is a part of every value; write exists() to match "
            'any value, or exact("") to match empty text'
        )
    # Both wildcards are counted, whichever the operator writes.
    if len(text.translate(ESCAPES).encode()) + 2 > LONGEST_PATTERN:
        return "the text is too long to search for"
    return None


def is_loose(value: Any) -> bool:
    """Return whether the value matches as a part of the field's text.

    An enum member matches exactly and a bare `str` loosely, as in the API's
    syntax.
    """
    return isinstance(value, str) and not isinstance(value, Enum)


def convert(kind: Kind, asked: SearchTerm, value: Any) -> Any:
    """Return the value as the kind's own type, or as it came."""
    if asked.op in WILDCARD:
        # A part of a member is plain text, and digits are kept as written.
        return value.value if isinstance(value, Enum) else value
    if isinstance(value, Enum):
        return value
    if isinstance(value, bool):
        # As the API spells it, so it equals no number.
        if kind is Kind.BOOLEAN:
            return value
        return "true" if value else "false"
    if isinstance(value, str):
        value = from_text(kind, value, ranged=asked.op in RANGE)
    if (
        isinstance(value, datetime) and value.tzinfo is None
        and value.time() == time.min
    ):
        return value.date()
    return value


def from_text(kind: Kind, text: str, *, ranged: bool) -> Any:
    """Return what the text spells, or the text if that is nothing."""
    if kind is Kind.BOOLEAN:
        return BOOLEANS.get(text, text)
    if ranged or kind is Kind.NUMBER:
        if match := NUMBER.fullmatch(text):
            return float(text) if match[1] else int(text)
    if ranged or kind in (Kind.DATE, Kind.MOMENT):
        if day := DAY.match(text):
            return from_date(day[0].replace("/", "-"), text[day.end():], text)
    return text


def from_date(day: str, rest: str, text: str) -> Any:
    """Return a day and the time after it, or `text` if they are none."""
    try:
        if not rest:
            return date.fromisoformat(day)
        return datetime.fromisoformat(day + rest)
    except ValueError:
        return text


def suits(field: Field, asked: SearchTerm) -> bool:
    """Return whether the API and the database read the values alike.

    A value of another type than the field's is compared as text by one and as
    a number by the other. The API does not have the times this SDK stamps on
    a record, and what it takes for an empty object is not known.
    """
    match field.kind:
        case Kind.TEXT:
            return all(
                isinstance(value, str) and value != ""
                for value in asked.values
            )
        case Kind.NUMBER:
            return all(
                isinstance(value, (int, float)) for value in asked.values
            )
        case Kind.BOOLEAN:
            return all(isinstance(value, bool) for value in asked.values)
        case Kind.DATE:
            return all(type(value) is date for value in asked.values)
    return False
