"""Use every game at once, or one game on its own.

Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
import asyncio

from scrydex import LorcanaClient, PokemonClient, Scrydex


async def main() -> None:
    async with Scrydex() as client:
        card = await client.pokemon.get_card("base1-4")
        print(card.name)
        card = await client.lorcana.get_card("HYPC-1")
        print(card.name)

    # A game's client has that game's calls on itself.
    async with PokemonClient() as client:
        card = await client.get_card("base1-4")
        print(card.name)

    async with LorcanaClient() as client:
        card = await client.get_card("HYPC-1")
        print(card.name)


if __name__ == "__main__":
    asyncio.run(main())
