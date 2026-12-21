from __future__ import annotations
from datetime import (
    datetime,
    timezone,
)


__all__ = (
    "utcnow",
)


def utcnow() -> datetime:
    """Return the current moment as an aware UTC `datetime`."""
    return datetime.now(timezone.utc)
