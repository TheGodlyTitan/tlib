"""Read what is stored, with no API key and no request.

Run ``02_retrieving_data.py`` first, to fill the database.
"""
from __future__ import annotations
import asyncio

from scrydex import LocalScrydex, NotFoundError


async def main() -> None:
    async with LocalScrydex() as client:
        try:
            card = await client.pokemon.get_card("me2-125")
        except NotFoundError as e:
            print(f"{e.id} is not stored")
        else:
            print(f"{card.name} was stored at {card.fetched_at}")

        for held in await client.storage.coverage():
            print(f"{held.tcg} {held.resource}: {held.held} stored")


if __name__ == "__main__":
    asyncio.run(main())
