"""
Example script to use the scrydex.py LocalClient

The LocalCient is a special client that only interacts with data
that is stored in the database. It has no API connection, and
does not require any API Key/Team ID to use.

It can be used to interact with the default storage, or your
own local storage that was previously used.
"""
from __future__ import annotations
import logging
import asyncio

from scrydex import (
    ScrydexConfig,
    LocalScrydex,
    NotFoundError
)


LOG = logging.getLogger("scrydex.example")

# The same config a `Scrydex` takes: the api_key and team_id in it are
# not required here, and would be ignored if they were given. The
# database must already exist.
CONFIG = ScrydexConfig(
    storage={"db_path": "scrydex.db"},
)


async def main() -> None:

    async with LocalScrydex(CONFIG) as client:

        CARD_ID = "base1-4" # Base Set Charizard #4


        try:

            card = await client.pokemon.get_card(CARD_ID)

        except NotFoundError as e:
            # Card is not in the database - Never been retrived from the API
            LOG.error(f"Card '{e.id}' is not in the database.")
            return

        # Card is in the database - Has been retrived previously from the API
        LOG.info(f"Card '{card.name}' retrieved from the database.")


if __name__ == "__main__":
    asyncio.run(main())
