from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Subtype",
)


class Subtype(ScrydexEnum):
    """A further classification a Pokemon TCG card carries."""

    ACE_SPEC               = "ACE SPEC"
    ANCIENT                = "Ancient"
    BREAK                  = "BREAK"
    BABY                   = "Baby"
    BASIC                  = "Basic"
    DELTA_SPECIES          = "Delta Species"
    EX                     = "EX"
    EX_LOWERCASE           = "ex"
    ETERNAMAX              = "Eternamax"
    FUSION_STRIKE          = "Fusion Strike"
    FUTURE                 = "Future"
    GX                     = "GX"
    GOLDENROD_GAME_CORNER  = "Goldenrod Game Corner"
    ITEM                   = "Item"
    LEGEND                 = "LEGEND"
    LEVEL_UP_UPPERCASE     = "LEVEL-UP"
    LEVEL_UP               = "Level-Up"
    MEGA                   = "MEGA"
    POKEMON_TOOL           = "Pokémon Tool"
    POKEMON_TOOL_F         = "Pokémon Tool F"
    PRIME                  = "Prime"
    PRISM_STAR             = "Prism Star"
    RADIANT                = "Radiant"
    RAPID_STRIKE           = "Rapid Strike"
    RESTORED               = "Restored"
    ROCKETS_SECRET_MACHINE = "Rocket's Secret Machine"
    SP                     = "SP"
    SINGLE_STRIKE          = "Single Strike"
    SPECIAL                = "Special"
    STADIUM                = "Stadium"
    STAGE_1                = "Stage 1"
    STAGE_2                = "Stage 2"
    STAR                   = "Star"
    SUPPORTER              = "Supporter"
    TAG_TEAM               = "TAG TEAM"
    TEAM_PLASMA            = "Team Plasma"
    TECHNICAL_MACHINE      = "Technical Machine"
    TERA                   = "Tera"
    TOOL                   = "Tool"
    ULTRA_BEAST            = "Ultra Beast"
    V                      = "V"
    VMAX                   = "VMAX"
    VSTAR                  = "VSTAR"
    V_UNION                = "V-UNION"

    # Fossil Subtypes
    CRANIDOS = "Cranidos"
    SHIELDON = "Shieldon"
    TYRUNT   = "Tyrunt"
    AMAURA   = "Amaura"
    ARCHEN   = "Archen"
    TIRTOUGA = "Tirtouga"


    __aliases__ = {
        "たね":              "Basic",
        "1進化":             "Stage 1",
        "2進化":             "Stage 2",
        "グッズ":            "Item",
        "サポート":          "Supporter",
        "スタジアム":         "Stadium",
        "ポケモンのどうぐ":   "Pokémon Tool",
        "基本":              "Basic",
        "特殊":              "Special",
    }

