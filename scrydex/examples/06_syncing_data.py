"""
Catalog data (cards, expansions, products) is bounded by what the publisher
releases, so it is brought into the local database with the ``sync_*``
methods. Listings are different: they are unbounded, so they are not synced
in bulk (see the listings example).

EU may want to update data within their local storage, without the need for
a return object. The sync methods handle this for them.

It's to be noted that this also works on unpopulated data within the
database, meaning the data does not need to be in the database for it to
be synced. It only needs to be a valid id.

Syncs can be limited with ``max_age``. Data is only requested from the
API if it was last fetched longer ago than that. Data that is not in the
database yet is always fetched. Without ``max_age``, data is always
requested.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from scrydex import Scrydex, ScrydexConfig
from scrydex.errors import NotFoundError, UnsupportedLanguageError
from scrydex.pokemon import Language
from scrydex.utils import setup_logging


# A child of "scrydex", so these records reach the handler setup_logging
# installs on that logger, while still being told apart from the SDK's own.
LOG = logging.getLogger("scrydex.examples")

config = ScrydexConfig(storage={"db_path": "scrydex.db"})


async def sync_a_catalog(client: Scrydex) -> None:
    """A whole game catalog (cards, expansions, products), or one expansion."""
    result = await client.pokemon.sync_catalog()
    LOG.info(
        "Synced %s cards, %s expansions, %s products",
        result.cards, result.expansions, result.products,
    )

    # Or scope it to one expansion.
    await client.pokemon.sync_catalog(expansion_id="base1")

async def sync_cards(client: Scrydex) -> None:
    """A single card, or every card within an expansion."""
    # Sync a single card (Pokemon).
    card_id = "base1-4"
    try:
        await client.pokemon.sync_cards(card_id=card_id)
    except NotFoundError:
        # If the ID does not match a valid api card id, an error is raised.
        LOG.error("Failed to sync card (ID: %s) - Card Not Found", card_id)

    # Or all cards within an expansion (Lorcana).
    expansion_id = "FBL"
    try:
        await client.lorcana.sync_expansions(expansion_id=expansion_id)
        await client.lorcana.sync_cards(expansion_id=expansion_id)
    except NotFoundError:
        LOG.error(
            "Failed to sync expansion (ID: %s) - Expansion Not Found",
            expansion_id,
        )


async def sync_specific_language(client: Scrydex) -> None:
    """
    Some games serve separate endpoints per language, which is how one
    language is synced on its own.

    A language is a scope of its own, so a Japanese catalog is tracked
    apart from the whole one. Pokemon is the only game the API was
    observed to serve a language path for, and it serves English and
    Japanese; any other language, and every language on any other
    game, is refused locally before a credit is spent.
    """
    try:
        result = await client.pokemon.sync_catalog(language=Language.ENGLISH)
    except UnsupportedLanguageError as e:
        LOG.error("%s is not supported for this.", e.language)
    else:
        LOG.info(
            "Synced %s cards, %s expansions, %s products",
            result.cards, result.expansions, result.products,
        )


async def sync_with_max_age(client: Scrydex) -> None:
    """
    Only sync if the stored data is older than the given age.

    Anything newer is skipped, so no API credits are spent on it.
    """
    card_id      = "base1-4"
    expansion_id = "FBL"
    try:
        await client.pokemon.sync_cards(card_id=card_id, max_age=timedelta(days=1))
        synced = await client.lorcana.sync_cards(
            expansion_id=expansion_id, max_age=timedelta(hours=12),
        )
        LOG.info("Synced %s cards for expansion: %s", synced, expansion_id)
    except NotFoundError:
        LOG.error("Failed to sync with max_age - ID Not Found")


async def main() -> None:
    # There is no `client.run` here, so configure logging once, before
    # the client is built. See the setup_logging example.
    setup_logging(logging.DEBUG)

    async with Scrydex(config) as client:
        await sync_a_catalog(client)
        #await sync_cards(client)
        #await sync_specific_language(client)
        #await sync_with_max_age(client)


if __name__ == "__main__":
    asyncio.run(main())
