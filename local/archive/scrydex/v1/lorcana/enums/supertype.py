from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Supertype",
)


class Supertype(StrEnum):
    
    CHARACTER   = "Character"
    ACTION      = "Action"
    ITEM        = "Item"
    LOCATION    = "Location"