"""
Listings are not bounded by what the publisher releases. They come from
sellers, change constantly, and cost credits to retrieve, so they are never
synced in bulk. Instead, EU picks a card and a sort order, and the SDK stores
that result as a snapshot (e.g. the 100 newest listings for a card).

A snapshot is always replaced as a whole. It is never partly refreshed, so it
cannot mix old and new listings. ``updated_at`` says how current it is.

Unlike catalog data, refreshing only works on snapshots that already exist.
Use ``discover_listings`` first to create one.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from scrydex import Scrydex, ScrydexConfig
from scrydex.errors import NotFoundError
from scrydex.pokemon import ListingSort


LOG = logging.getLogger("scrydex.examples")

config = ScrydexConfig(storage={"db_path": "scrydex.db"})


async def main() -> None:

    async with Scrydex(config) as client:

        card_id = "base1-4"

        # Discover: create (or replace) a snapshot for this card and sort.
        # The size is stored with the snapshot, so a refresh can replay it.
        try:
            await client.pokemon.discover_listings(
                card_id = card_id,
                sort    = ListingSort.NEWEST,
                n       = 100,
            )
            await client.pokemon.discover_listings(
                card_id = card_id,
                sort    = ListingSort.CHEAPEST,
                n       = 50,
            )
        except NotFoundError:
            LOG.error("Failed to discover listings (ID: %s) - Card Not Found", card_id)
            return

        # Read a snapshot from the local database (no API call).
        snapshot = await client.pokemon.get_listings(card_id, ListingSort.NEWEST)
        if snapshot is not None:
            LOG.info(
                "%s listings, fetched at %s",
                len(snapshot.data), snapshot.updated_at,
            )

        # Refresh stored snapshots. Each one is re-fetched in full using the
        # parameters it was discovered with, then replaced. Snapshots newer
        # than max_age are skipped, and the stalest are refreshed first.
        #
        # max_snapshots is a budget guard: it caps how many snapshots one call
        # may refresh, so a single call can never spend an unbounded number of
        # credits. It does not cap the size of any one snapshot.
        refreshed = await client.pokemon.refresh_listings(
            card_id=card_id,                 # omit to consider every stored snapshot
            max_age       = timedelta(minutes=30),
            max_snapshots = 25,
        )
        LOG.info("Refreshed %s listing snapshots", refreshed)

        # Working through a larger backlog: repeat until a call comes back
        # under the cap, meaning there is nothing stale left.
        while True:
            refreshed = await client.pokemon.refresh_listings(
                max_age       = timedelta(minutes=30),
                max_snapshots = 25,
            )
            if refreshed < 25:
                break


if __name__ == "__main__":
    asyncio.run(main())