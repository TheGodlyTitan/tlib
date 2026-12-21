from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Rarity",
    "RarityCode",
)


class Rarity(StrEnum):
    
    SECRET_RARE = "Secret Rare"
    

class RarityCode(StrEnum):
    
    SECRET_RARE = "SEC"