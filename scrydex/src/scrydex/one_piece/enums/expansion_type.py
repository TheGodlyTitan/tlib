from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ExpansionType",
)


class ExpansionType(ScrydexEnum):
    """What kind of release a One Piece Card Game expansion is."""

    EXTRA_BOOSTER   = "Extra Booster"
    PROMO           = "Promo"
    PREMIUM_BOOSTER = "Premium Booster"
    BOOSTER_PACK    = "Booster Pack"
    STARTER_DECK    = "Starter Deck"