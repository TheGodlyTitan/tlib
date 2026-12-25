from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Domain",
)


class Domain(ScrydexEnum):
    """A Riftbound card's domain, which is its colour identity."""

    COLORLESS = "Colorless"
    ORDER     = "Order"
    CHAOS     = "Chaos"
    BODY      = "Body"
    MIND      = "Mind"
    CALM      = "Calm"
    FURY      = "Fury"