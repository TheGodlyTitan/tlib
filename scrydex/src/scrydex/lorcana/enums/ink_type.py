from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "InkType",
)


class InkType(ScrydexEnum):
    """The ink colour a Disney Lorcana card belongs to."""

    AMBER    = "Amber"
    AMETHYST = "Amethyst"
    EMERALD  = "Emerald"
    RUBY     = "Ruby"
    SAPPHIRE = "Sapphire"
    STEEL    = "Steel"