from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Variant",
)


class Variant(StrEnum):
    
    NORMAL   = "normal"
    HOLOFOIL = "holofoil"
    ALT_ART  = "altArt"
    BETA     = "beta"
    LINK_RARE_ALT_ART = "linkRareAltArt"