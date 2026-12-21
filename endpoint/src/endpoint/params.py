"""Holds the parameter markers and how one goes into a request.

A marker says where an argument belongs: the path, the query string, a
header, or the body. `binding.py` decides which marker an unannotated
parameter gets; this module only describes the four destinations.

An SDK writes a marker inside `Annotated`:

```python
limit: Annotated[int, Query()] = 20
```
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
from datetime import date, time
from enum import StrEnum, Enum

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from typing import Any


__all__ = (
    "encode_collection",
    "flatten_pairs",
    "query_scalar",
    "encode_query",
    "bare_media",
    "QueryStyle",
    "JSON_MEDIA",
    "Location",
    "Header",
    "Query",
    "Param",
    "Path",
    "Body",
)


JSON_MEDIA = "application/json"
"""The media type a body is sent as unless its marker says otherwise."""


class Location(StrEnum):
    """Where in a request one argument is placed."""

    PATH   = "path"
    QUERY  = "query"
    HEADER = "header"
    BODY   = "body"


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


@dataclass(frozen=True, slots=True)
class Param:
    """Base marker describing where one argument goes and under what name.

    Attributes
    ----------
    alias : `str` | `None`
        The wire name, where it differs from the Python parameter name.
        `None` uses the parameter name unchanged.
    encoder : `Callable[[Any], str]` | `None`
        Renders one value as text, where the default rendering is not
        what the API reads. Applied to each item of a collection.
        Ignored for a body, which a codec encodes.
    """

    alias:   str | None                  = None
    encoder: Callable[[Any], str] | None = field(default=None, kw_only=True)

    @property
    def location(self) -> Location:
        """Return the request component this marker targets.

        Every concrete marker overrides this; the base raises because a
        bare `Param` names no destination.
        """
        # style: ignore[property-io] -- an abstract hook, not I/O
        raise NotImplementedError

    def wire_name(self, python_name: str) -> str:
        """Return the name to send `python_name` under."""
        return self.alias or python_name

    def render(self, value: object) -> str:
        """Return one scalar as the text this marker sends."""
        if self.encoder is not None:
            return self.encoder(value)
        return query_scalar(value)


@dataclass(frozen=True, slots=True)
class Path(Param):
    """Marks an argument as filling a ``{placeholder}`` in the path."""

    @property
    def location(self) -> Location:
        return Location.PATH


@dataclass(frozen=True, slots=True)
class Query(Param):
    """Marks an argument as a query-string parameter.

    Attributes
    ----------
    style : `QueryStyle`
        How a list, tuple or set value is serialised.
    send_none : `bool`
        Whether a `None` value is sent as an empty parameter. False omits
        the parameter entirely, which is what most APIs expect.
    spread : `bool`
        Whether the value is a model or mapping whose fields are each a
        query parameter of their own. Fields left `None` are omitted.
    """

    style:     QueryStyle = QueryStyle.REPEAT
    send_none: bool       = False
    spread:    bool       = False

    @property
    def location(self) -> Location:
        return Location.QUERY


@dataclass(frozen=True, slots=True)
class Header(Param):
    """Marks an argument as a request header."""

    @property
    def location(self) -> Location:
        return Location.HEADER

    def wire_name(self, python_name: str) -> str:
        """Return the header name, with underscores read as hyphens."""
        return self.alias or python_name.replace("_", "-")


@dataclass(frozen=True, slots=True)
class Body(Param):
    """Marks an argument as the request body.

    Attributes
    ----------
    media_type : `str`
        The ``Content-Type`` to send. The default encodes the value as
        JSON; ``multipart/form-data`` sends it as files; any type with a
        registered codec goes through that. A `bytes` value is sent as
        it is under every type but multipart.
    """

    media_type: str = JSON_MEDIA

    @property
    def location(self) -> Location:
        return Location.BODY


def bare_media(label: str) -> str:
    """Return a media type in lowercase, without its parameters."""
    return label.split(";")[0].strip().lower()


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

    raise AssertionError(f"unhandled query style {style!r}")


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
