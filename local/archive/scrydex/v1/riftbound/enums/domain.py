from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Domain",
)


class Domain(StrEnum):
    
    COLORLESS = "Colorless"
    ORDER     = "Order"
    CHAOS     = "Chaos"
    BODY      = "Body"
    MIND      = "Mind"
    CALM      = "Calm"
    FURY      = "Fury"