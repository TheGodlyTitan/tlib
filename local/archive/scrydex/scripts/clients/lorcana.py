from __future__ import annotations
import logging
import asyncio


from scrydex import (
    LorcanaClient,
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
   

async def card_methods(client: LorcanaClient) -> None:
    
    if card := await client.get_card("FBL-242", pop_reports=True):
        LOG.info(
            f"[Lorcana]: Retrieved card: {card.name} (ID: {card.id}) "
            f"| Pop Report: {len(card.variants[0].pop_reports)}"
        )
        
    cards = await client.get_expansion_cards("me2")
    LOG.info(
        f"[Lorcana]: Retrieved {len(cards)} cards from: "
        f"{cards[0].expansion.name} (ID: {cards[0].expansion.id})"
    )
    
    iter_count = 0
    async for i in client.get_all_cards(limit=500, pop_reports=True):
        iter_count += 1
    LOG.info(f"[Lorcana]: Retrieved {iter_count} cards total")


async def expansion_methods(client: LorcanaClient) -> None:
    
    if expansion := await client.get_expansion("me2"):
        LOG.info(
            f"[Lorcana]: Retrieved expansion: "
            f"{expansion.name} (ID: {expansion.id})"
        )
    
    iter_count = 0
    async for i in client.get_all_expansions():
        iter_count += 1 
    LOG.info(f"[Lorcana]: Retrieved {iter_count} expansions total")


async def listing_methods(client: LorcanaClient) -> None:
    
    listing_id = "6d690f4c-e467-432a-9735-2ecc493ba012"
    if listing := await client.get_listing(listing_id):
        LOG.info(
            f"[Lorcana]: Retrieved listing: "
            f"{listing.title} (card_id={listing.card_id})"
        )
    
    #listings = await client.get_card_listings("me2-125")
    #LOG.info(f"[Lorcana]: Retrieved {len(listings)} listings")
    
    iter_count = 0
    async for i in client.get_all_listings(limit=500):
        iter_count += 1 
    LOG.info(f"[Lorcana]: Retrieved {iter_count} listings total")
    
    
async def product_methods(client: LorcanaClient) -> None:
    
    if product := await client.get_product("me1-s1"):
        LOG.info(f"[Lorcana]: Retrieved listing: {product.name} (id={product.id})")
    
    if products := await client.get_expansion_products("me1"):
        LOG.info(f"[Lorcana]: Retrieved {len(products)} products for: {products[0].id}")
    
    iter_count = 0
    async for i in client.get_all_products():
        iter_count += 1
    LOG.info(f"[Lorcana]: Retrieved {iter_count} products total")
        
    
async def main() -> None:
    try:
        async with LorcanaClient(CONFIG) as client:
            await card_methods(client)
            await expansion_methods(client)
            await listing_methods(client)
            await product_methods(client)
    except CreditCapError as e:
        LOG.error(f"[Credit Cap]: Account API Credit Cap Hit: {e}")
        
    
if __name__ == "__main__":
    asyncio.run(main())