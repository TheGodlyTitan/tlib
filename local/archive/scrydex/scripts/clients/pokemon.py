from __future__ import annotations
import logging
import asyncio


from scrydex import (
    PokemonClient,
    ScrydexConfig,
    CreditCapError,
    PlanAccessError,
)
from scrydex.utils import setup_logging

LOG = logging.getLogger('scrydex.scripts')

async def card_methods(client: PokemonClient) -> None:
    
    if card := await client.get_card("me2-125"):
        LOG.info(f"[Pokemon]: Retrieved card: {card.name} (ID: {card.id})")
        
    cards = await client.get_expansion_cards("me2")
    LOG.info(
        f"[Pokemon]: Retrieved {len(cards)} cards from: "
        f"{cards[0].expansion.name} (ID: {cards[0].expansion.id})"
    )
    
    iter_count = 0
    async for i in client.get_all_cards(limit=500):
        iter_count += 1
    LOG.info(f"[Pokemon]: Retrieved {iter_count} cards total")


async def expansion_methods(client: PokemonClient) -> None:
    
    if expansion := await client.get_expansion("me2"):
        LOG.info(
            f"[Pokemon]: Retrieved expansion: "
            f"{expansion.name} (ID: {expansion.id})"
        )
    
    iter_count = 0
    async for i in client.get_all_expansions():
        iter_count += 1 
    LOG.info(f"[Pokemon]: Retrieved {iter_count} expansions total")


async def listing_methods(client: PokemonClient) -> None:
    
    #await client.discover_listings("base1-4", n=200)
    await client.get_listings("base1-4")
    await client.refresh_listings("base1-4", max_snapshots=1)


async def product_methods(client: PokemonClient) -> None:
    
    if product := await client.get_product("me1-s1"):
        LOG.info(f"[Pokemon]: Retrieved listing: {product.name} (id={product.id})")
    
    if products := await client.get_expansion_products("base5"):
        LOG.info(f"[Pokemon]: Retrieved {len(products)} products for: {products[0].id}")
    
    iter_count = 0
    async for i in client.get_all_products():
        iter_count += 1
    LOG.info(f"[Pokemon]: Retrieved {iter_count} products total")
        
    
async def main() -> None:
    setup_logging(logging.DEBUG)
    config = ScrydexConfig(db_path="scrydex.db")
    try:
        async with PokemonClient(config) as client:
            await card_methods(client)
            #await expansion_methods(client)
            #await listing_methods(client)
            #await product_methods(client)
    except CreditCapError as e:
        LOG.error(f"[Credit Cap]: Account API Credit Cap Hit: {e}")
    except PlanAccessError as e:
        LOG.error(f"[Plan Access]: Account lacks privileges: {e}")
        
    
if __name__ == "__main__":
    asyncio.run(main())