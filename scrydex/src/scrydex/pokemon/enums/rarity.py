from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Rarity",
    "RarityCode",
)


class Rarity(ScrydexEnum):
    """How rare a Pokemon TCG printing is, as the API names it."""

    # Online Pokemon TCG Rarities (TCG Pocket)
    DIAMOND_1 = "1 Diamond"
    DIAMOND_2 = "2 Diamond"
    DIAMOND_3 = "3 Diamond"
    DIAMOND_4 = "4 Diamond"
    STAR_1    = "1 Star"
    STAR_2    = "2 Star"
    STAR_3    = "3 Star"
    CROWN     = "Crown"

    ACE_SPEC_RARE             = "ACE SPEC Rare"
    ACE_SPEC                  = "ACE SPEC"
    AMAZING_RARE              = "Amazing Rare"
    CLASSIC_COLLECTION        = "Classic Collection"
    COMMON                    = "Common"
    DOUBLE_RARE               = "Double Rare"
    HOLO_RARE_V               = "Holo Rare V"
    HOLO_RARE_VMAX            = "Holo Rare VMAX"
    HOLO_RARE_VSTAR           = "Holo Rare VSTAR"
    HYPER_RARE                = "Hyper Rare"
    ILLUSTRATION_RARE         = "Illustration Rare"
    LEGEND                    = "LEGEND"
    PIKACHU_RARE              = "Pikachu Rare"
    POCKET_PROMO              = "Pocket Promo"
    PROMO                     = "Promo"
    RADIANT_RARE              = "Radiant Rare"
    RARE                      = "Rare"
    RARE_ACE                  = "Rare ACE"
    RARE_BREAK                = "Rare BREAK"
    RARE_HOLO                 = "Rare Holo"
    RARE_HOLO_EX              = "Rare Holo EX"
    RARE_HOLO_GX              = "Rare Holo GX"
    RARE_HOLO_LV_X            = "Rare Holo LV.X"
    RARE_HOLO_STAR            = "Rare Holo Star"
    RARE_HOLO_V               = "Rare Holo V"
    RARE_HOLO_VMAX            = "Rare Holo VMAX"
    RARE_HOLO_VSTAR           = "Rare Holo VSTAR"
    RARE_HOLO_EX_LOWERCASE    = "Rare Holo ex"
    RARE_PRIME                = "Rare Prime"
    RARE_PRISM_STAR           = "Rare Prism Star"
    RARE_RAINBOW              = "Rare Rainbow"
    RARE_SECRET               = "Rare Secret"
    RARE_SHINING              = "Rare Shining"
    RARE_SHINY                = "Rare Shiny"
    RARE_SHINY_GX             = "Rare Shiny GX"
    RARE_ULTRA                = "Rare Ultra"
    SHINY_RARE                = "Shiny Rare"
    SPECIAL_ILLUSTRATION_RARE = "Special Illustration Rare"
    SUPER_RARE                = "Super Rare"
    TRAINER_GALLERY_RARE_HOLO = "Trainer Gallery Rare Holo"
    ULTRA_RARE                = "Ultra Rare"
    UNCOMMON                  = "Uncommon"
    BLACK_WHITE_RARE          = "Black White Rare"
    MEGA_HYPER_RARE           = "Mega Hyper Rare"
    MEGA_ULTRA_RARE           = "Mega Ultra Rare"
    MEGA_ATTACK_RARE          = "Mega Attack Rare"
    ART_RARE                  = "Art Rare"
    SPECIAL_ART_RARE          = "Special Art Rare"
    FUTURISTIC_RARE           = "Futuristic Rare"
    RGB_RARE                  = "RGB Rare"
    SHINY_ULTRA_RARE          = "Shiny Ultra Rare"
    TRIPLE_RARE               = "Triple Rare"
    SHINY_SUPER_RARE          = "Shiny Super Rare"
    CHARACTER_RARE            = "Character Rare"
    CHARACTER_SUPER_RARE      = "Character Super Rare"
    PRISM_RARE                = "Prism Rare"

    # Every value the API spells for a rarity this enum already has a
    # member for, mapped onto that member's own value, so a Japanese
    # card's rarity and an English card's both validate to the same
    # member and no caller branches on the language.
    #
    # The Japanese column is derived rather than translated: such a card
    # carries its own `rarity` alongside `translation.en.rarity`. Where
    # the two readings of one rarity disagree, both spellings resolve
    # here.
    __aliases__ = {
        "通常":                     "Common",
        "非":                      "Uncommon",
        "希少":                     "Rare",
        "プロモ":                    "Promo",
        "レアホロ":                   "Rare Holo",
        "ホロ":                     "Rare Holo LV.X",
        "ダブルレア":                  "Double Rare",
        "トリプルレア":                 "Triple Rare",
        "スーパーレア":                 "Super Rare",
        "ウルトラレア":                 "Ultra Rare",
        "ハイパーレア":                 "Hyper Rare",
        "アートレア":                  "Art Rare",
        "スペシャルアートレア":             "Special Art Rare",
        "色違いレア":                  "Shiny Rare",
        "色違い超レア":                 "Shiny Super Rare",
        "キャラクターレア":               "Character Rare",
        "超高級キャラクター":              "Character Super Rare",
        "プリズムレア":                 "Prism Rare",
        "ピカチュウレア":                "Pikachu Rare",
        "レジェンド":                  "LEGEND",
        "シークレットレア":               "Rare Secret",
        "メガアタックレア":               "Mega Attack Rare",
        "超ウルトラレア":                "Mega Ultra Rare",
        "RGBレア":                   "RGB Rare",
        "フューチャリスティックレア":          "Futuristic Rare",
        "黒白稀":                    "Black White Rare",

        # Two en spellings the API also uses for a member it already
        # spells another way.
        "Rare Holo ☆":             "Rare Holo Star",
        "Secret Rare":              "Rare Secret",
    }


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
