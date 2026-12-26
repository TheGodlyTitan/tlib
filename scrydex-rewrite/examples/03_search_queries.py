"""Search cards and expansions.

A search can be read once: with ``async for``, ``to_list()`` or ``first()``.
Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
from datetime import date
import asyncio

from scrydex import Scrydex
from scrydex.pokemon import Supertype
from scrydex.query import after, contains, exact, gte, startswith


async def main() -> None:
    async with Scrydex() as client:
        # Pages are bought as they are read. `limit` bounds the spend.
        results = client.pokemon.search_cards(
            name      = startswith("Char"),
            supertype = Supertype.POKEMON,
            limit     = 20,
        )
        async for card in results:
            print(card.name, card.id)
        print(f"answered by {results.source}, {results.total_count} matches")

        expansions = await client.mtg.search_expansions(
            name         = contains("Commander"),
            release_date = after(date(2020, 1, 1)),
        ).to_list()
        print(f"{len(expansions)} expansions")

        card = await client.pokemon.search_cards(name="Charizard").first()
        print("none" if card is None else card.name)

        # `local=True` reads only the database, and costs nothing. Without it,
        # a range on a text field such as `hp` is bought from the API.
        strong = await client.pokemon.search_cards(
            expansion={"id": exact("base1")}, hp=gte(100), local=True,
        ).to_list()
        print(f"{len(strong)} stored cards with 100 HP or more")


if __name__ == "__main__":
    asyncio.run(main())
