"""
Game base models.

Every model in a game namespace inherits from that game's base model
(PokemonCard -> PokemonModel, LorcanaExpansion -> LorcanaModel), so you
can tell which game a model belongs to with a single isinstance check.
There is no shared cross-game card model: models from different
games never match each other's base class.
"""
from __future__ import annotations

import asyncio

from scrydex import Scrydex
from scrydex.lorcana import LorcanaExpansion, LorcanaModel
from scrydex.pokemon import PokemonCard, PokemonModel


def describe_tcg(model: object) -> str:
    """Return the game a Scrydex model belongs to."""
    if isinstance(model, PokemonModel):
        return "Pokémon"
    if isinstance(model, LorcanaModel):
        return "Lorcana"
    return "unknown"


async def main() -> None:
    async with Scrydex() as client:
        card: PokemonCard = await client.pokemon.get_card("base1-4")
        expansion: LorcanaExpansion = await client.lorcana.get_expansion("FBL-242")

    # Each model is an instance of its own game's base model...
    assert isinstance(card, PokemonModel)
    assert isinstance(expansion, LorcanaModel)

    # ...and never of another game's.
    assert not isinstance(card, LorcanaModel)
    assert not isinstance(expansion, PokemonModel)

    # Practical use: route mixed results by game.
    for model in (card, expansion):
        print(f"{type(model).__name__}: {describe_tcg(model)}")
    # PokemonCard: Pokémon
    # LorcanaExpansion: Lorcana


if __name__ == "__main__":
    asyncio.run(main())