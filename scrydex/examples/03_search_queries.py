"""
This example outlines how to build queries to find specific cards and
expansions, and the three ways to read the results.

scrydex.py abstracts the API's search capabilities. A search names the fields
it filters by as keywords, and the SDK converts them to a SQL query for
local storage or a Lucene-like URL query for the API.

Every ``search_*`` method returns a ``SearchResults``, which can be read once:

- ``async for item in results``   one at a time, as pages arrive
- ``await results.to_list()``     all of them, as a list
- ``await results.first()``       only the first, or ``None``

Requires ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` set in the environment.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date

from scrydex import Scrydex, ScrydexConfig
from scrydex.utils import setup_logging
from scrydex.mtg import MTGExpansion
from scrydex.pokemon import Supertype
from scrydex.query import after, contains, startswith


LOG = logging.getLogger("scrydex.examples")

config = ScrydexConfig(storage={"db_path": "scrydex.db"})


async def stream_pokemon_cards(client: Scrydex) -> None:
    """
    Pokémon cards whose name starts with "Char".

    Read with ``async for``: each card is usable as soon as its page
    arrives, and memory stays flat however many cards match.

    ``any_of`` would read better here -- one query for several subtypes
    -- but the API answers the grouped form with HTTP 500 and bills it,
    so against the API it raises. See docs/queries.md.
    """
    found = 0
    async for card in client.pokemon.search_cards(
        name      = startswith("Char"),
        supertype = Supertype.POKEMON,
    ):
        LOG.info("%s (%s)", card.name, card.id)
        found += 1

    LOG.info("Found %d matching Pokémon cards.", found)


async def list_mtg_expansions(client: Scrydex) -> None:
    """
    MTG expansions with "Commander" in the name, released since 2020.

    Read with ``to_list``: the results are small, and a list can be
    sorted, counted and indexed.
    """
    expansions: list[MTGExpansion] = await client.mtg.search_expansions(
        name         = contains("Commander"),
        release_date = after(date(2020, 1, 1)),
    ).to_list()

    for expansion in sorted(expansions, key=lambda e: e.release_date):
        LOG.info("%s (%s), released %s",
                 expansion.name, expansion.id, expansion.release_date)

    LOG.info("Found %d matching MTG expansions.", len(expansions))


async def first_pokemon_card(client: Scrydex) -> None:
    """
    The first card named exactly "Charizard".

    Read with ``first``: stops after one result, so no further pages are
    fetched.
    """
    card = await client.pokemon.search_cards(name="Charizard").first()

    if card is None:
        LOG.info("No card named Charizard.")
    else:
        LOG.info("First Charizard: %s (%s)", card.name, card.id)


async def main() -> None:
    setup_logging()
    async with Scrydex(config) as client:
        await stream_pokemon_cards(client)
        #await list_mtg_expansions(client)
        #await first_pokemon_card(client)


if __name__ == "__main__":
    asyncio.run(main())