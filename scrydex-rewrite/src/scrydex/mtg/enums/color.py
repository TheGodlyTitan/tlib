from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Color",
)


class Color(ScrydexEnum):
    """A colour a Magic: The Gathering card belongs to."""

    WHITE = "W"
    BLUE  = "U"
    BLACK = "B"
    RED   = "R"
    GREEN = "G"