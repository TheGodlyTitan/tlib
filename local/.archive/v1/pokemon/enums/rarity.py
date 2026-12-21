from __future__ import annotations

from enum import StrEnum

__all__ = ("CardRarity",)


class CardRarity(StrEnum):
    """Every rarity in the corpus, which is what the sweep paid for.

    Harvested 2026-11-12 from 17,041 card records spanning every
    expansion, by ``scripts/harvest_enums.py``. Members are ordered by
    value so a later harvest inserts rather than reshuffles.

    Two pairs differ only in case or word order, and both halves of each
    are real: ``Rare Holo EX`` is the 2003-2007 mechanic and
    ``Rare Holo ex`` the Scarlet & Violet one, so the latter is
    ``RARE_HOLO_EX_LOWERCASE``; ``Holo Rare V`` beside ``Rare Holo V`` is
    the API spelling one expansion a different way round.
    """

    DIAMOND_1 = "1 Diamond"
    STAR_1 = "1 Star"
    DIAMOND_2 = "2 Diamond"
    STAR_2 = "2 Star"
    DIAMOND_3 = "3 Diamond"
    STAR_3 = "3 Star"
    DIAMOND_4 = "4 Diamond"
    ACE_SPEC_RARE = "ACE SPEC Rare"
    AMAZING_RARE = "Amazing Rare"
    CLASSIC_COLLECTION = "Classic Collection"
    COMMON = "Common"
    CROWN = "Crown"
    DOUBLE_RARE = "Double Rare"
    HOLO_RARE_V = "Holo Rare V"
    HOLO_RARE_VMAX = "Holo Rare VMAX"
    HOLO_RARE_VSTAR = "Holo Rare VSTAR"
    HYPER_RARE = "Hyper Rare"
    ILLUSTRATION_RARE = "Illustration Rare"
    LEGEND = "LEGEND"
    PIKACHU_RARE = "Pikachu Rare"
    POCKET_PROMO = "Pocket Promo"
    PROMO = "Promo"
    RADIANT_RARE = "Radiant Rare"
    RARE = "Rare"
    RARE_ACE = "Rare ACE"
    RARE_BREAK = "Rare BREAK"
    RARE_HOLO = "Rare Holo"
    RARE_HOLO_EX = "Rare Holo EX"
    RARE_HOLO_GX = "Rare Holo GX"
    RARE_HOLO_LV_X = "Rare Holo LV.X"
    RARE_HOLO_STAR = "Rare Holo Star"
    RARE_HOLO_V = "Rare Holo V"
    RARE_HOLO_VMAX = "Rare Holo VMAX"
    RARE_HOLO_VSTAR = "Rare Holo VSTAR"
    RARE_HOLO_EX_LOWERCASE = "Rare Holo ex"
    RARE_PRIME = "Rare Prime"
    RARE_PRISM_STAR = "Rare Prism Star"
    RARE_RAINBOW = "Rare Rainbow"
    RARE_SECRET = "Rare Secret"
    RARE_SHINING = "Rare Shining"
    RARE_SHINY = "Rare Shiny"
    RARE_SHINY_GX = "Rare Shiny GX"
    RARE_ULTRA = "Rare Ultra"
    SHINY_RARE = "Shiny Rare"
    SPECIAL_ILLUSTRATION_RARE = "Special Illustration Rare"
    TRAINER_GALLERY_RARE_HOLO = "Trainer Gallery Rare Holo"
    ULTRA_RARE = "Ultra Rare"
    UNCOMMON = "Uncommon"
