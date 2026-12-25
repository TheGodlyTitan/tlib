from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Source",
)


class Source(StrEnum):
    """What answered a search."""

    API   = "api"
    LOCAL = "local"
