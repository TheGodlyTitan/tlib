from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Supertype",
)


class Supertype(ScrydexEnum):
    """The top-level classification of a Riftbound card."""

    CHAMPION  = "Champion"
    BASIC     = "Basic"
    SIGNATURE = "Signature"
    TOKEN     = "Token"