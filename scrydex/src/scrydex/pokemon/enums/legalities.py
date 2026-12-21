from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "LegalityFormat",
)


class LegalityFormat(ScrydexEnum):
    """A Pokemon TCG tournament format a card may be legal in."""

    STANDARD   = "Standard"
    UNLIMITED  = "Unlimited"
    EXPANDED   = "Expanded"
    GYM_LEADER = "Gym Leader Challenge"
