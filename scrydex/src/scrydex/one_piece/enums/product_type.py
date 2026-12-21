from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ProductType",
)


class ProductType(ScrydexEnum):
    """What kind of sealed product this is, as the API names it.

    Notes
    -----
    The members are the forms the game is sold in rather than a list
    read off the API. A value missing here is logged and kept as its raw
    string, per `ScrydexEnum`.
    """

    DOUBLE_PACK    = "Double Pack"
    BOOSTER_BOX    = "Booster Box"
    CASE           = "Case"
    BOOSTER_PACK   = "Booster Pack"
    OTHER          = "Other"
    TIN            = "Tin"
    COLLECTION_BOX = "Collection Box"
    BUNDLE         = "Bundle"
    DECK           = "Deck"
    STARTER_DECK   = "Starter Deck"
