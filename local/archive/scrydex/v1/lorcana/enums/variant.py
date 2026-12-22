from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Variant",
)


class Variant(StrEnum):
    
    NORMAL    = "normal"
    COLD_FOIL = "coldFoil"
    HOLOFOIL  = "holofoil"