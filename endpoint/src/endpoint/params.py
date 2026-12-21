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
from dataclasses import dataclass
from enum import StrEnum

if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = (
    "encode_collection",
    "query_scalar",
    "encode_query",
    "QueryStyle",
    "Location",
    "Header",
    "Query",
    "Param",
    "Path",
    "Body",
)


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
    """

    alias: str | None = None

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
    """

    style:     QueryStyle = QueryStyle.REPEAT
    send_none: bool       = False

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
        JSON; ``multipart/form-data`` sends it as files.
    """

    media_type: str = "application/json"

    @property
    def location(self) -> Location:
        return Location.BODY


def encode_query(
    name:  str,
    value: object,
    style: QueryStyle,
) -> list[tuple[str, str]]:
    """Return `value` as query pairs, in the convention `style` names.

    A collection renders per `style`; a scalar renders as one pair
    regardless of it. Booleans render lowercase.

    Returns
    -------
    `list[tuple[str, str]]`
        One pair per emitted parameter. Empty if `value` is an empty
        collection, since no API reads an empty repeat as a value.
    """
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [query_scalar(item) for item in value]
        return encode_collection(name, items, style)

    return [(name, query_scalar(value))]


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
    """Return one scalar as its query-string text."""
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)
