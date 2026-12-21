from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ExpansionType",
)


class ExpansionType(ScrydexEnum):
    """What kind of release a Gundam Card Game expansion is."""

    SUPPLEMENTAL  = "Supplemental"
    BOOSTER_PACK  = "Booster Pack"
    STARTER_DECK  = "Starter Deck"
    BOOSTER       = "Booster"
    EXTRA_BOOSTER = "Extra Booster"
    PROMO         = "Promo"