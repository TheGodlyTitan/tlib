from __future__ import annotations

from .models import Range


__all__ = (
    "RangeMap",
)


type RangeMap[K] = dict[K, Range]