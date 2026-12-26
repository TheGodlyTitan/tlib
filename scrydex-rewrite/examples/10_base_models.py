"""Tell which game a model belongs to.

Every model of a game derives from that game's base model. Set
``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
import asyncio

from scrydex import Scrydex
from scrydex.lorcana import LorcanaModel
from scrydex.pokemon import PokemonModel


async def main() -> None:
    async with Scrydex() as client:
        pokemon = await client.pokemon.get_card("base1-4")
        lorcana = await client.lorcana.get_card("HYPC-1")

    for card in (pokemon, lorcana):
        if isinstance(card, PokemonModel):
            print(f"{card.name}: Pokémon")
        elif isinstance(card, LorcanaModel):
            print(f"{card.name}: Lorcana")


if __name__ == "__main__":
    asyncio.run(main())
