from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ProductType",
)


class ProductType(ScrydexEnum):
    """What kind of sealed product this is, as the API names it."""

    BOOSTER_PACK      = "Booster Pack"
    BOOSTER_BUNDLE    = "Booster Bundle"
    BOOSTER_BOX       = "Booster Box"
    ELITE_TRAINER_BOX = "Elite Trainer Box"
    OTHER             = "Other"
    BLISTER           = "Blister"
    BLISTER_PACK      = "Blister Pack"
    TIN               = "Tin"
    BUILT_AND_BATTLE  = "Build & Battle"
    THEME_DECK        = "Theme Deck"
    COLLECTION        = "Collection"
    CHEST             = "Chest"
    DECK              = "Deck"
    CASE              = "Case"
    COLLECTION_BOX    = "Collection Box"
    BATTLE_DECK       = "Battle Deck"
    BUNDLE            = "Bundle"
    PRERELEASE_KIT    = "Prerelease Kit"
