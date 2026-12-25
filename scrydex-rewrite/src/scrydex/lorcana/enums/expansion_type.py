from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ExpansionType",
)


class ExpansionType(ScrydexEnum):
    """What kind of release a Disney Lorcana expansion is."""

    ILLUMINEERS_QUEST = "Illumineer's Quest"
    PROMO             = "Promo"
    MAIN              = "Main"