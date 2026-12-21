from __future__ import annotations

from enum import StrEnum

__all__ = ("CardSubtype",)


class CardSubtype(StrEnum):
    """Every subtype in the corpus. A card carries several.

    Harvested 2026-11-12 from 17,041 card records spanning every
    expansion, by ``scripts/harvest_enums.py``. Members are ordered by
    value so a later harvest inserts rather than reshuffles.

    ``EX`` and ``ex`` are different mechanics twenty years apart, which is
    why the Scarlet & Violet one is ``EX_LOWERCASE`` rather than a
    duplicate. ``LEVEL-UP`` and ``Level-Up`` are the same mechanic spelled
    two ways by the API, and a strict enum has to hold both.
    """

    ACE_SPEC = "ACE SPEC"
    ANCIENT = "Ancient"
    BREAK = "BREAK"
    BABY = "Baby"
    BASIC = "Basic"
    DELTA_SPECIES = "Delta Species"
    EX = "EX"
    ETERNAMAX = "Eternamax"
    FUSION_STRIKE = "Fusion Strike"
    FUTURE = "Future"
    GX = "GX"
    GOLDENROD_GAME_CORNER = "Goldenrod Game Corner"
    ITEM = "Item"
    LEGEND = "LEGEND"
    LEVEL_UP_UPPERCASE = "LEVEL-UP"
    LEVEL_UP = "Level-Up"
    MEGA = "MEGA"
    POKEMON_TOOL = "Pokémon Tool"
    POKEMON_TOOL_F = "Pokémon Tool F"
    PRIME = "Prime"
    PRISM_STAR = "Prism Star"
    RADIANT = "Radiant"
    RAPID_STRIKE = "Rapid Strike"
    RESTORED = "Restored"
    ROCKETS_SECRET_MACHINE = "Rocket's Secret Machine"
    SP = "SP"
    SINGLE_STRIKE = "Single Strike"
    SPECIAL = "Special"
    STADIUM = "Stadium"
    STAGE_1 = "Stage 1"
    STAGE_2 = "Stage 2"
    STAR = "Star"
    SUPPORTER = "Supporter"
    TAG_TEAM = "TAG TEAM"
    TEAM_PLASMA = "Team Plasma"
    TECHNICAL_MACHINE = "Technical Machine"
    TERA = "Tera"
    TOOL = "Tool"
    ULTRA_BEAST = "Ultra Beast"
    V = "V"
    VMAX = "VMAX"
    VSTAR = "VSTAR"
    EX_LOWERCASE = "ex"
