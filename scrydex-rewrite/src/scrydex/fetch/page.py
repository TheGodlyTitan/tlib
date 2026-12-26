from __future__ import annotations
from typing import TYPE_CHECKING, Any
from dataclasses import dataclass

if TYPE_CHECKING:
    from collections.abc import Mapping
    import aiosqlite
    from scrydex.api import ScrydexResponse


__all__ = (
    "Page",
)


@dataclass(frozen=True, slots=True)
class Page:
    """One page of a collection, its records already stored.

    Attributes
    ----------
    ids : `frozenset[str]`
        The records held as rows. One that cannot be a row is left out.
    rows : `Mapping[str, aiosqlite.Row]`
        The rows as they are now, which may be newer than the page.
    replayed : `bool`
        Whether the page came from storage and may be out of date.
    """

    response:    ScrydexResponse
    records:     list[Any]
    total_count: int
    ids:         frozenset[str]
    rows:        Mapping[str, aiosqlite.Row]
    replayed:    bool
