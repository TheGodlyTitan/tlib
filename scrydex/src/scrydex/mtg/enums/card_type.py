from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "CardType",
)


class CardType(ScrydexEnum):
    """What kind of card a Magic: The Gathering card is."""

    ARTIFACT       = "Artifact"
    BATTLE         = "Battle"
    CONSPIRACY     = "Conspiracy"
    CREATURE       = "Creature"
    DUNGEON        = "Dungeon"
    ENCHANTMENT    = "Enchantment"
    INSTANT        = "Instant"
    KINDRED        = "Kindred"
    LAND           = "Land"
    PHENOMENON     = "Phenomenon"
    PLANE          = "Plane"
    PLANESWALKER   = "Planeswalker"
    SCHEME         = "Scheme"
    SORCERY        = "Sorcery"
    VANGUARD       = "Vanguard"
    TOKEN          = "Token"
    CARD           = "Card"
    EMBLEM         = "Emblem"
    TRIBAL         = "Tribal"
    SUMMON         = "Summon"
    STICKERS       = "Stickers"
    EVENT          = "Event"
    WOLF           = "Wolf"
    ELEMENTAL      = "Elemental"
    TOLKIEN        = "Tolkien"
    LICID          = "Licid"
    POLY           = "Poly"
    JAGUAR         = "Jaguar"
    DRAGON         = "Dragon"
    GOBLIN         = "Goblin"
    KNIGHTS        = "Knights"
    LEGEND         = "Legend"
    UNIVERSEWALKER = "Universewalker"
    INKLING        = "Inkling"
    ELITE          = "Elite"
    HERO           = "Hero"
    BOSS           = "Boss"
    SCARIEST       = "Scariest"
    YOULL          = "You'll"
    EVER           = "Ever"
    SEE            = "See"
    EATURECRAY     = "Eaturecray"
    PHENOME_NOM    = "Phenome-nom"

    ERROR_INSTANT_LOWER   = "instant"
    """The lowercase spelling the API also serves for
    `CardType.INSTANT`."""

    ERROR_PLANE_CASE      = "pLAnE"
    """The mixed-case spelling the API also serves for
    `CardType.PLANE`."""