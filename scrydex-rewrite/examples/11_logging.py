"""Show the SDK's log records.

The SDK logs under ``scrydex`` and configures nothing by itself. Set
``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
import asyncio
import logging

from scrydex import Scrydex, setup_logging


# A child of "scrydex", so it uses the handler set up below.
LOG = logging.getLogger("scrydex.examples")


async def main() -> None:
    # Once, before the client. `client.run()` does this by itself.
    setup_logging(logging.DEBUG)

    async with Scrydex() as client:
        card = await client.pokemon.get_card("base1-4")
        LOG.info("read %s (%s)", card.name, card.id)


if __name__ == "__main__":
    asyncio.run(main())
