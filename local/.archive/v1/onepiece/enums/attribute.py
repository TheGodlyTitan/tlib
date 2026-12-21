from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Attribute",
)


class Attribute(StrEnum):
    
    WILDCARD    = "?"
    SPECIAL     = "Special"
    WISDOM      = "Wisdom"
    STRIKE      = "Strike"
    RANGED      = "Ranged"
    SLASH       = "Slash"
    
    
    
   