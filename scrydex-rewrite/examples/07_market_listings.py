"""Buy a card's market listings, and read them again for free.

Listings are stored as snapshots: one card in one order, replaced whole.
Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
from datetime import timedelta
import asyncio

from scrydex import Scrydex
from scrydex.pokemon import ListingSort


async def main() -> None:
    async with Scrydex() as client:
        await client.pokemon.discover_listings(
            "base1-4", ListingSort.CHEAPEST, n=50,
        )

        # Reads the database, never the API.
        snapshot = await client.pokemon.get_listings(
            "base1-4", ListingSort.CHEAPEST,
        )
        if snapshot is not None:
            print(f"{len(snapshot.data)} listings at {snapshot.updated_at}")

        # Buy stored snapshots again, oldest first, at most 25 of them.
        count = await client.pokemon.refresh_listings(
            max_age=timedelta(minutes=30), max_snapshots=25,
        )
        print(f"{count} snapshots replaced")


if __name__ == "__main__":
    asyncio.run(main())
