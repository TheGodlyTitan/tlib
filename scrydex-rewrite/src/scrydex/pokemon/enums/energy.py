from __future__ import annotations

from scrydex.lib import ScrydexEnum

__all__ = (
    "EnergyType",
)


class EnergyType(ScrydexEnum):
    """A Pokemon TCG energy type."""

    COLORLESS = "Colorless"
    FIRE      = "Fire"
    WATER     = "Water"
    GRASS     = "Grass"
    LIGHTNING = "Lightning"
    FIGHTING  = "Fighting"
    PSYCHIC   = "Psychic"
    DARKNESS  = "Darkness"
    METAL     = "Metal"
    DRAGON    = "Dragon"
    FAIRY     = "Fairy"

    FREE        = "Free"

    # The ja printing, which is one kanji per type on the card. 草, 炎
    # and 無 came from a ja sweep; the rest are the same closed set of
    # eleven and are unobserved rather than guessed at - a wrong one
    # still only logs and keeps its raw value. 「Free」 has no ja form
    # observed yet.
    __aliases__ = {
        "無":       "Colorless",
        "炎":       "Fire",
        "水":       "Water",
        "草":       "Grass",
        "雷":       "Lightning",
        "闘":       "Fighting",
        "超":       "Psychic",
        "悪":       "Darkness",
        "鋼":       "Metal",
        "ドラゴン": "Dragon",
        "妖":       "Fairy",
    }
