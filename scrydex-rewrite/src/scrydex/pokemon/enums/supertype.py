from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Supertype",
)


class Supertype(ScrydexEnum):
    """The top-level classification of a Pokemon TCG card."""

    POKEMON = "Pokémon"
    TRAINER = "Trainer"
    ENERGY  = "Energy"

    # The ja printing of the same three.
    __aliases__ = {
        "ポケモン":   "Pokémon",
        "トレーナー": "Trainer",
        "エネルギー": "Energy",
    }

