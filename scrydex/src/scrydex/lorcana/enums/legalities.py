from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "LegalityFormat",
)


class LegalityFormat(ScrydexEnum):
    """A Disney Lorcana tournament format a card may be legal in."""

    CORE     = "Core"
    STANDARD = "Standard"
    INFINITY = "Infinity"
