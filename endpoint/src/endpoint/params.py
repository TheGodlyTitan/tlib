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
from enum import StrEnum

from .messages import (
    query_scalar,
    JSON_MEDIA,
    QueryStyle,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any


__all__ = (
    "Location",
    "Header",
    "Param",
    "Query",
    "Body",
    "Path",
)


class Location(StrEnum):
    """Where in a request one argument is placed."""

    PATH   = "path"
    QUERY  = "query"
    HEADER = "header"
    BODY   = "body"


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
