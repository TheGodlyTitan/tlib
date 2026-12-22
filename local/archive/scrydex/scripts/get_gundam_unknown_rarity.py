from __future__ import annotations
import logging
import asyncio


from scrydex import (
    GundamClient,
    ScrydexConfig,
    CreditCapError
)
from scrydex.gundam import Rarity
from scrydex.utils import setup_logging

LOG = logging.getLogger('scrydex.scripts')

setup_logging()

CONFIG = ScrydexConfig(
    db_path="scrydex.db",
    endpoint_ttl_seconds=0,
)
   

async def unknown_rarity(client: GundamClient) -> None:
    
    async for card in client.search_cards(
        rarity=Rarity.UNKNOWN, local=True
    ):
        LOG.info(f"Found Card: {card.name} (ID: {card.id}) | Rarity Code: {card.rarity_code}")


async def main() -> None:
    try:
        async with GundamClient(CONFIG) as client:
            await unknown_rarity(client)
    except CreditCapError as e:
        LOG.error(f"[Credit Cap]: Account API Credit Cap Hit: {e}")
        
    
if __name__ == "__main__":
    asyncio.run(main())