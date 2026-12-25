from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Color",
)


class Color(ScrydexEnum):
    """A colour a Gundam Card Game card belongs to."""

    BLUE   = "Blue"
    GREEN  = "Green"
    WHITE  = "White"
    RED    = "Red"
    PURPLE = "Purple"

    @classmethod
    def _missing_(cls, value: object) -> Color | None:
        if isinstance(value, str):
            key = value.strip().casefold()
            for member in cls:
                if member.value.casefold() == key:
                    return member
        return None
