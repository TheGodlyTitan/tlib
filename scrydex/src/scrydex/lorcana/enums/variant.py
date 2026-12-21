from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Variant",
)


class Variant(ScrydexEnum):
    """A printing variant a Disney Lorcana card exists in."""

    NORMAL    = "normal"
    COLD_FOIL = "coldFoil"
    HOLOFOIL  = "holofoil"