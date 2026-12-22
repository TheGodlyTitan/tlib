"""Builds the ``sort`` values Congress.gov accepts.

The API spells a sort as a field and a direction separated by a space:
``updateDate asc``. A space is legal in a query value and HTTPX encodes
it, so nothing special is needed to send one -- but a caller should not
have to remember the spelling. The API's documentation names two fields:
``updateDate`` on every sortable collection, and ``introducedDate`` on
bills.
"""
from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Direction",
    "SortField",
    "Sort",
)


class Direction(StrEnum):
    """Which way a sorted collection runs."""

    ASC  = "asc"
    DESC = "desc"


class SortField(StrEnum):
    """The fields the API documents as sortable."""

    UPDATE_DATE     = "updateDate"
    INTRODUCED_DATE = "introducedDate"


class Sort:
    """One sort instruction, rendered as the API spells it.

    Examples
    --------
    >>> str(Sort.newest())
    'updateDate desc'
    >>> str(Sort(SortField.INTRODUCED_DATE, Direction.ASC))
    'introducedDate asc'
    """

    __slots__ = ("direction", "field")

    def __init__(
        self,
        field:     SortField = SortField.UPDATE_DATE,
        direction: Direction = Direction.DESC,
    ) -> None:
        self.field     = field
        self.direction = direction

    @classmethod
    def newest(cls) -> Sort:
        """Return a sort putting the most recently updated item first."""
        return cls(SortField.UPDATE_DATE, Direction.DESC)

    @classmethod
    def oldest(cls) -> Sort:
        """Return a sort putting the least recently updated item first."""
        return cls(SortField.UPDATE_DATE, Direction.ASC)

    def __str__(self) -> str:
        return f"{self.field.value} {self.direction.value}"

    def __repr__(self) -> str:
        return f"Sort({self.field.value!r}, {self.direction.value!r})"
