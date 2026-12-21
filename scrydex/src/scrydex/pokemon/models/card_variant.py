from __future__ import annotations

from scrydex.models import CardVariant
from scrydex.pokemon import Variant
from .base import PokemonModel


__all__ = (
    "PokemonCardVariant",
)


PokemonCardVariant = CardVariant[PokemonModel, Variant]
"""One printing variant of a Pokemon TCG card, with its market data.

Exactly the shared `CardVariant` shape, so this is the shared model
scoped to this game rather than a class of its own: a `CardVariant`,
a `PokemonModel` and a `SharedModel`, with its images, marketplaces,
pop reports and prices all scoped to this game too.
"""
