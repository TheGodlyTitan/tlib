"""Read cards and expansions.

A ``get_`` call reads the database first and asks the API only for what is
missing. Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
import asyncio

from scrydex import Scrydex


async def main() -> None:
    async with Scrydex() as client:
        # One credit the first time, free after that.
        card = await client.pokemon.get_card("me2-125")
        print(f"{card.name} ({card.id})")

        # A card carries its expansion, so this is already stored.
        expansion = await client.pokemon.get_expansion(card.expansion.id)
        print(f"{expansion.name} ({expansion.id})")

        # One credit for every page of 100 cards.
        cards = await client.pokemon.get_expansion_cards("base1", limit=10)
        print(f"{len(cards)} cards")

        async for each in client.pokemon.get_all_expansions():
            print(each.name)


if __name__ == "__main__":
    asyncio.run(main())
