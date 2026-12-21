from __future__ import annotations
import logging
import asyncio


from scrydex import (
    MTGClient,
    ScrydexConfig,
    CreditCapError
)
from scrydex.utils import setup_logging

LOG = logging.getLogger('scrydex.scripts')

setup_logging()

CONFIG = ScrydexConfig(
    db_path="scrydex.db",
    endpoint_ttl_seconds=0,
)
   

async def card_methods(client: MTGClient) -> None:
    
    if card := await client.get_card("KTK-214", pop_reports=False):
        LOG.info(
            f"[Lorcana]: Retrieved card: {card.name} (ID: {card.id}) "
            f"| Pop Report: {len(card.variants[0].pop_reports)}"
        )
        
    cards = await client.get_expansion_cards("KTK")
    LOG.info(
        f"[Lorcana]: Retrieved {len(cards)} cards from: "
        f"{cards[0].expansion.name} (ID: {cards[0].expansion.id})"
    )
    
    iter_count = 0
    async for i in client.get_all_cards(limit=500, pop_reports=False):
        iter_count += 1
    LOG.info(f"[Lorcana]: Retrieved {iter_count} cards total")


async def expansion_methods(client: MTGClient) -> None:
    
    if expansion := await client.get_expansion("KTK"):
        LOG.info(
            f"[Lorcana]: Retrieved expansion: "
            f"{expansion.name} (ID: {expansion.id})"
        )
    
    iter_count = 0
    async for i in client.get_all_expansions():
        iter_count += 1 
    LOG.info(f"[Lorcana]: Retrieved {iter_count} expansions total")


async def listing_methods(client: MTGClient) -> None:
    pass
    
    
async def product_methods(client: MTGClient) -> None:
    pass
        
    
async def main() -> None:
    try:
        async with MTGClient(CONFIG) as client:
            await card_methods(client)
            await expansion_methods(client)
            await listing_methods(client)
            await product_methods(client)
    except CreditCapError as e:
        LOG.error(f"[Credit Cap]: Account API Credit Cap Hit: {e}")
        
    
if __name__ == "__main__":
    asyncio.run(main())