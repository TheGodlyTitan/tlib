from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Supertype",
)


class Supertype(StrEnum):
    
    BASIC       = "Basic"
    LEGENDARY   = "Legendary"
    ONGOING     = "Ongoing"
    SNOW        = "Snow"
    WORLD       = "World"