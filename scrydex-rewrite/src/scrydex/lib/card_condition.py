from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "CardCondition",
)


class CardCondition(ScrydexEnum):
    """The condition a raw card price is quoted for."""

    HEAVILY_PLAYED    = "HP"
    DAMAGED           = "DM"
    MODERATELY_PLAYED = "MP"
    LIGHTLY_PLAYED    = "LP"
    NEAR_MINT         = "NM"
