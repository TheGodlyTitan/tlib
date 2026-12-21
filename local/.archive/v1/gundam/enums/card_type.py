from __future__ import annotations
from enum import StrEnum


__all__ = (
    "CardType",
)


class CardType(StrEnum):
    
    UNIT        = "UNIT"
    PILOT       = "PILOT"
    COMMAND     = "COMMAND"
    BASE        = "BASE"
    UNIT_TOKEN  = "UNIT TOKEN"
    EX_BASE     = "EX BASE"
    EX_RESOURCE = "EX RESOURCE"
