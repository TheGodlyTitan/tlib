from __future__ import annotations

from enum import StrEnum

__all__ = ("CardType",)


class CardType(StrEnum):
    """The energy types a card attacks, costs and resists in.

    There is no ``NONE`` member. The sketch declared ``NONE = None``, which
    a ``StrEnum`` cannot take at all, and the API expresses "no type" as an
    empty list rather than as a value.
    """

    COLORLESS = "Colorless"
    FIRE = "Fire"
    WATER = "Water"
    GRASS = "Grass"
    LIGHTNING = "Lightning"
    FIGHTING = "Fighting"
    PSYCHIC = "Psychic"
    DARKNESS = "Darkness"
    METAL = "Metal"
    DRAGON = "Dragon"
    FAIRY = "Fairy"
