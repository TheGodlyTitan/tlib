"""Normalize API field formats shared across games."""
from __future__ import annotations

from typing import Annotated
from datetime import date

from pydantic import BeforeValidator


__all__ = (
    "ListOrEmpty",
    "StrList",
    "ApiDate",
)


def slashes_to_dashes(value: object) -> object:
    """Replace slashes in date strings with hyphens."""
    if isinstance(value, str):
        return value.replace("/", "-")
    return value


def none_to_empty(value: object) -> object:
    """Return an empty list for `None`, or the original value."""
    return [] if value is None else value


def str_to_list(value: object) -> object:
    """Wrap a string in a one-element list."""
    return [value] if isinstance(value, str) else value


# Plain assignments: a `type` statement would add $defs to every model schema.
ApiDate = Annotated[  # typing: ignore[alias-form]
    date,
    BeforeValidator(slashes_to_dashes),
]
"""A `datetime.date` for a field the API formats with slashes."""


type ListOrEmpty[T] = Annotated[list[T], BeforeValidator(none_to_empty)]
"""A list for a field the API sends as `null` when it holds nothing.

The field stays required: a response that omits it entirely is still a
response the model rejects.
"""


StrList = Annotated[  # typing: ignore[alias-form]
    ListOrEmpty[str],
    BeforeValidator(str_to_list),
]
"""A list of strings for a field the API sometimes sends as a bare
string.

A `null` becomes `[]`, the same as any other `ListOrEmpty`.
"""
