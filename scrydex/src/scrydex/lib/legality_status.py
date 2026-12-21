from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "LegalityStatus",
)


class LegalityStatus(ScrydexEnum):
    """A card's legality in a tournament format."""

    LEGAL     = "Legal"
    NOT_LEGAL = "Not Legal"
