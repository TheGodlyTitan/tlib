from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "RarityCode",
)


class RarityCode(ScrydexEnum):
    """The short code the API pairs with a Pokemon TCG rarity."""

    COMMON                    = "C"
    UNCOMMON                  = "U"
    RARE                      = "R"
    DOUBLE_RARE               = "RR"
    SPECIAL_ILLUSTRATION_RARE = "SIR"
    SUPER_RARE                = "SR"
    ULTRA_RARE                = "UR"
    ILLUSTRATION_RARE         = "IR"
    MEGA_HYPER_RARE           = "MHR"
    MEGA_ULTRA_RARE           = "MUR"
    MEGA_ATTACK_RARE          = "MAR"
    BLACK_WHITE_RARE          = "BWR"
    SHINY_ULTRA_RARE          = "SSR"

    # Japanese Special Rarity Codes
    ART_RARE         = "AR"
    SPECIAL_ART_RARE = "SAR"
    FUTURISTIC_RARE  = "FUR"
    RGB_RARE         = "RGB"

    # Symbol Rarity Codes
    # Some rarities (early sets) use symbols rather than letters.
    RARE_HOLO       = "★H"
    COMMON_SYMBOL   = "●"
    UNCOMMON_SYMBOL = "♦"
    RARE_SYMBOL     = "★"

    # Online Rarity Codes
    DIAMOND_1 = "◇"
    DIAMOND_2 = "◇◇"
    DIAMOND_3 = "◇◇◇"
    DIAMOND_4 = "◇◇◇◇"
    STAR_1    = "☆"
    STAR_2    = "☆☆"
    STAR_3    = "☆☆☆"
    CROWN     = "♛"

    # Uncoded Rarities
    # Some rarities use there explicit rarity name as the code.
    RARE_SHINING       = "Rare Shining"
    RARE_SHINY         = "Rare Shiny"
    RARE_HOLO_EX_LOWER = "Rare Holo ex"
    RARE_HOLO_EX_UPPER = "Rare Holo EX"
    RARE_PRIME         = "Rare Prime"
    RARE_ULTRA         = "Rare Ultra"
    RARE_BREAK         = "Rare BREAK"
    RARE_HOLO_GX       = "Rare Holo GX"

    RARE_HOLO_V     = "Rare Holo V"
    RARE_HOLO_VMAX  = "Rare Holo VMAX"
    RARE_HOLO_VSTAR = "Rare Holo VSTAR"
    HOLO_RARE_V     = "Holo Rare V"
    HOLO_RARE_VMAX  = "Holo Rare VMAX"
    HOLO_RARE_VSTAR = "Holo Rare VSTAR"

    # Unknown Rarities
    # These codes do not match any known existing rarities
    PKR          = "PKR"
    A            = "A"
    ROCKET_PROMO = "Rocket Promo"
    PROMO_UPPER  = "PROMO"
    HR           = "HR"
    ACE          = "ACE"
    S            = "S"
