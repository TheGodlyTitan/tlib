from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Location",
)


class Location(StrEnum):
    """Where in a request one argument is placed."""

    PATH   = "path"
    QUERY  = "query"
    HEADER = "header"
    BODY   = "body"
