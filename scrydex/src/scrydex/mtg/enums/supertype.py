from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Supertype",
)


class Supertype(ScrydexEnum):
    """The top-level classification of a Magic: The Gathering card."""

    BASIC     = "Basic"
    LEGENDARY = "Legendary"
    ONGOING   = "Ongoing"
    SNOW      = "Snow"
    WORLD     = "World"
    HOST      = "Host"