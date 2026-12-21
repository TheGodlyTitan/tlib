from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Color",
)


class Color(ScrydexEnum):
    """A colour a One Piece Card Game card belongs to."""

    YELLOW = "Yellow"
    PURPLE = "Purple"
    BLACK  = "Black"
    GREEN  = "Green"
    BLUE   = "Blue"
    RED    = "Red"

    GREEN_LOWER = "green"
    """The lowercase spelling the API also serves for
    `Color.GREEN`."""