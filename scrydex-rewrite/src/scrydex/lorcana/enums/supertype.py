from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Supertype",
)


class Supertype(ScrydexEnum):
    """The top-level classification of a Disney Lorcana card."""

    CHARACTER = "Character"
    ACTION    = "Action"
    ITEM      = "Item"
    LOCATION  = "Location"