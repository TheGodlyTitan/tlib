from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from .field import Field
    from .search_term import SearchTerm


__all__ = (
    "Clause",
)


@dataclass(frozen=True, slots=True)
class Clause:
    """One field and the term asked of it."""

    field: Field
    term:  SearchTerm
