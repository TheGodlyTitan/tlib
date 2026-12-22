from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date, time
from enum import StrEnum, Enum

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


__all__ = (
    "encode_collection",
    "flatten_pairs",
    "encode_query",
    "query_scalar",
    "QueryStyle",
)


class QueryStyle(StrEnum):
    """How a collection-valued query parameter is serialised.

    APIs disagree on this and the difference is not cosmetic: an API
    expecting ``?id=1,2`` reads ``?id=1&id=2`` as a single value of
    ``1``.
    """

    REPEAT  = "repeat"
    COMMA   = "comma"
    SPACE   = "space"
    BRACKET = "bracket"
    INDEXED = "indexed"


def encode_query(
    name:   str,
    value:  object,
    style:  QueryStyle,
    render: Callable[[object], str] | None = None,
) -> list[tuple[str, str]]:
    """Return `value` as query pairs, in the convention `style` names.

    A collection renders per `style`; a scalar renders as one pair
    regardless of it. A mapping renders as ``name[key]`` pairs.

    Parameters
    ----------
    render
        Renders one scalar as text. `None` uses `query_scalar`.

    Returns
    -------
    `list[tuple[str, str]]`
        One pair per emitted parameter. Empty if `value` is an empty
        collection, since no API reads an empty repeat as a value.
    """
    text = render or query_scalar
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [text(item) for item in value]
        return encode_collection(name, items, style)

    if isinstance(value, dict):
        return flatten_pairs(name, value, text)

    return [(name, text(value))]


def flatten_pairs(
    name:   str,
    value:  object,
    render: Callable[[object], str] | None = None,
) -> list[tuple[str, str]]:
    """Return a nested value as pairs, nesting written in brackets.

    ``{"a": {"b": [1]}}`` under ``x`` gives ``x[a][b][0]=1``. `None`
    renders as empty text, which form APIs read as clearing a field.
    """
    if isinstance(value, dict):
        children = [(f"{name}[{key}]", item) for key, item in value.items()]
    elif isinstance(value, (list, tuple)):
        children = [(f"{name}[{at}]", item) for at, item in enumerate(value)]
    else:
        text = "" if value is None else (render or query_scalar)(value)
        return [(name, text)]

    return [
        pair for key, item in children
        for pair in flatten_pairs(key, item, render)
    ]


def encode_collection(
    name:  str,
    items: Sequence[str],
    style: QueryStyle,
) -> list[tuple[str, str]]:
    """Return one collection's query pairs under `style`."""
    if not items:
        return []

    match style:
        case QueryStyle.REPEAT:
            return [(name, item) for item in items]
        case QueryStyle.COMMA:
            return [(name, ",".join(items))]
        case QueryStyle.SPACE:
            return [(name, " ".join(items))]
        case QueryStyle.BRACKET:
            return [(f"{name}[]", item) for item in items]
        case QueryStyle.INDEXED:
            return [
                (f"{name}[{index}]", item)
                for index, item in enumerate(items)
            ]

    # No cover: every member of the enum has its case above.
    raise AssertionError(f"unhandled {style!r}")  # pragma: no cover


def query_scalar(value: object) -> str:
    """Return one scalar as its query-string text.

    Booleans render lowercase, an `Enum` member as its value, and a date
    or time in ISO 8601.
    """
    if isinstance(value, Enum):
        value = value.value
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (date, time)):
        return value.isoformat()
    return str(value)
