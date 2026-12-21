"""
This example goes over how the SDK's built-in types and enums can be used
when interacting with retrieved data.

Enums are exposed per game, so the same name (e.g. ``CardType``) can exist
in several games with different members. When working with more than one
game in the same module, alias the imports with their game name to avoid
conflicts.
"""
from __future__ import annotations

import asyncio
import logging

from scrydex import Scrydex
from scrydex.gundam import (
    ExpansionType as GundamExpansionType,
    CardType as GundamCardType,
)
from scrydex.riftbound import (
    ExpansionType as RiftboundExpansionType,
    CardType as RiftboundCardType,
)


LOG = logging.getLogger("scrydex.examples")


async def main() -> None:

    async with Scrydex() as client:

        # Enum members can be compared directly against retrieved data (Gundam)
        gundam_card = await client.gundam.get_card("EB01-001")
        if gundam_card.type == GundamCardType.UNIT:
            LOG.info(f"Gundam Card: {gundam_card.name} - is a Unit.")

        gundam_expansion = await client.gundam.get_expansion("EB01")
        if gundam_expansion.type == GundamExpansionType.EXTRA_BOOSTER:
            LOG.info(
                f"Gundam Expansion: {gundam_expansion.name} - "
                f"is an Extra Booster.",
            )

        # Other games work the same way, with their own enums
        riftbound_card = await client.riftbound.get_card("RAD-71")
        if riftbound_card.type == RiftboundCardType.GEAR:
            # The raw API value is available through ``.value``
            LOG.info(
                f"Riftbound Card: {riftbound_card.name} - is a "
                f"'{riftbound_card.type.value}' type.",
            )

        riftbound_expansion = await client.riftbound.get_expansion("RAD")
        if riftbound_expansion.type == RiftboundExpansionType.MAIN:
            LOG.info(
                f"Riftbound Expansion: {riftbound_expansion.name} - "
                f"is a main set.",
            )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())