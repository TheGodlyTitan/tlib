from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Rarity",
    "RarityCode",
)


class Rarity(StrEnum):
    
    PROMO           = "Promo"
    COMMON          = "Common"
    UNCOMMON        = "Uncommon"
    RARE            = "Rare"
    LEGEND_RARE     = "Legend Rare"
    
    # API Inconsistancy Issue
    UNKNOWN         = "Unknown" 
    LINK_COMMON     = "Link Common"
    LINK_UNCOMMON   = "Link Uncommon"
    LINK_RARE       = "Link Rare"
    

class RarityCode(StrEnum):
    
    PROMO           = "P"
    COMMON          = "C"
    UNCOMMON        = "U"
    RARE            = "R"
    LEGEND_RARE     = "LR"
    LINK_COMMON     = "LKC"
    LINK_UNCOMMON   = "LKU"
    LINK_RARE       = "LKR"