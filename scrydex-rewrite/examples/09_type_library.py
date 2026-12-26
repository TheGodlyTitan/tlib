"""Compare fields with a game's own enums.

Two games can use one enum name, so import with an alias. Set
``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
import asyncio

from scrydex import Scrydex
from scrydex.gundam import CardType as GundamCardType
from scrydex.riftbound import CardType as RiftboundCardType


async def main() -> None:
    async with Scrydex() as client:
        card = await client.gundam.get_card("EB01-001")
        print(card.name, card.type == GundamCardType.UNIT)

        card = await client.riftbound.get_card("RAD-71")
        print(card.name, card.type == RiftboundCardType.GEAR)


if __name__ == "__main__":
    asyncio.run(main())
