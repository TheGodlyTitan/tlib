"""
This example shows how logging is set up within the SDK, for the two ways
the SDK is typically used:

1. A long-running client that receives events (``client.run``).
2. A short script that makes a few requests (``async with Scrydex()``).

The SDK logs under the ``scrydex`` logger. Setting up logging only controls
where those messages go and how verbose they are; your own loggers work
independently of it.
"""
from __future__ import annotations

import asyncio
import logging

from scrydex import Scrydex
from scrydex.errors import NotFoundError
from scrydex.events import PopulationUpdate
from scrydex.utils import setup_logging


# Your own logger. Use __name__ (or any name you like) so your messages can be
# told apart from the SDK's, which are logged under "scrydex".
LOG = logging.getLogger(__name__)


def run_event_client() -> None:
    """
    Logging while the client runs in its own event loop (``client.run``).

    ``run`` configures logging for you. Pass nothing to use the SDK's built-in
    logger, or pass your own handler and level as shown here.
    """
    client = Scrydex()

    @client.event
    async def on_pop_report_update(event: PopulationUpdate) -> None:
        # Handle your webhook event here.
        LOG.info("Population report updated")

    client.run(
        log_handler = logging.FileHandler("scrydex.log"),
        log_level   = logging.DEBUG,
        root_logger=True,  # Also configure the root logger, so your own loggers
                           # (like LOG above) use the same handler and level.
    )


async def run_script() -> None:
    """
    Logging for a script that uses the client as an async context manager.

    There is no ``run`` here, so configure logging yourself, once, before the
    client is created.
    """
    setup_logging(
        level   = logging.INFO,
        handler = logging.FileHandler("scrydex.log"),
    )

    async with Scrydex() as client:
        try:
            card = await client.pokemon.get_card("base1-4")
            LOG.info("Retrieved card: %s (ID: %s)", card.name, card.id)
        except NotFoundError as e:
            LOG.error("Failed to retrieve card with ID: %s", e.id)


if __name__ == "__main__":
    # Pick one. run_event_client() starts its own loop and blocks;
    # run_script() is a normal coroutine.
    asyncio.run(run_script())