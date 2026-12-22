from __future__ import annotations
from dataclasses import dataclass

from .location import Location
from .base import Param


__all__ = (
    "Path",
)


@dataclass(frozen=True, slots=True)
class Path(Param):
    """Marks an argument as filling a ``{placeholder}`` in the path."""

    @property
    def location(self) -> Location:
        return Location.PATH
