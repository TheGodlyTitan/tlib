from __future__ import annotations
from dataclasses import dataclass

from .location import Location
from .base import Param


__all__ = (
    "Header",
)


@dataclass(frozen=True, slots=True)
class Header(Param):
    """Marks an argument as a request header."""

    @property
    def location(self) -> Location:
        return Location.HEADER

    def wire_name(self, python_name: str) -> str:
        """Return the header name, with underscores read as hyphens."""
        return self.alias or python_name.replace("_", "-")
