from __future__ import annotations
from enum import StrEnum


__all__ = (
    "CardType",
)


class CardType(StrEnum):
    
    ARTIFACT    = "Artifact"
    BATTLE      = "Battle"
    CONSPIRACY  = "Conspiracy"
    CREATURE    = "Creature"
    DUNGEON     = "Dungeon"
    ENCHANTMENT = "Enchantment"
    INSTANT     = "Instant"
    KINDRED = "Kindred"
    LAND = "Land"
    PHENOMENON = "Phenomenon"
    PLANE = "Plane"
    PLANESWALKER = "Planeswalker"
    SCHEME = "Scheme"
    SORCERY = "Sorcery"
    VANGUARD = "Vanguard"
    TOKEN    = "Token"