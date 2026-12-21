from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Variant",
)


class Variant(ScrydexEnum):
    """A printing variant a Riftbound card exists in."""

    NORMAL = "normal"
    FOIL   = "foil"