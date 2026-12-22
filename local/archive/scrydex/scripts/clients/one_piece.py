from __future__ import annotations
import logging
import asyncio


from scrydex import (
    OnePieceClient,
    ScrydexConfig,
    CreditCapError,
    PlanAccessError,
)
from scrydex.utils import setup_logging

LOG = logging.getLogger('scrydex.scripts')

setup_logging()

CONFIG = ScrydexConfig(
    db_path="scrydex.db",
    endpoint_ttl_seconds=0,
)
   

async def card_methods(client: OnePieceClient) -> None:
    
    if card := await client.get_card("OP18-001", pop_reports=False):
        LOG.info(
            f"[One Piece]: Retrieved card: {card.name} (ID: {card.id}) "
            f"| Pop Report: {len(card.variants[0].pop_reports)}"
        )
        
    cards = await client.get_expansion_cards("OP18")
    LOG.info(
        f"[One Piece]: Retrieved {len(cards)} cards from: "
        f"{cards[0].expansion.name} (ID: {cards[0].expansion.id})"
    )
    
    iter_count = 0
    async for i in client.get_all_cards(limit=500, pop_reports=False):
        iter_count += 1
    LOG.info(f"[One Piece]: Retrieved {iter_count} cards total")


async def expansion_methods(client: OnePieceClient) -> None:
    
    if expansion := await client.get_expansion("OP18"):
        LOG.info(
            f"[One Piece]: Retrieved expansion: "
            f"{expansion.name} (ID: {expansion.id})"
        )
    
    iter_count = 0
    async for i in client.get_all_expansions():
        iter_count += 1 
    LOG.info(f"[One Piece]: Retrieved {iter_count} expansions total")

    
async def product_methods(client: OnePieceClient) -> None:
    
    #if product := await client.get_product("OP18"):
    #    LOG.info(f"[One Piece]: Retrieved listing: {product.name} (id={product.id})")
    
    if products := await client.get_expansion_products("OP18"):
        LOG.info(
            f"[One Piece]: Retrieved {len(products)} products "
            f"for: {products[0].id}"
        )
    
    iter_count = 0
    async for i in client.get_all_products():
        iter_count += 1
    LOG.info(f"[One Piece]: Retrieved {iter_count} products total")
        

async def listing_methods(client: OnePieceClient) -> None:
    """
    No known listing endpoint for One Piece.
    """
    
    
async def main() -> None:
    try:
        async with OnePieceClient(CONFIG) as client:
            await card_methods(client)
            await expansion_methods(client)
            await product_methods(client)
            #await listing_methods(client)
    except CreditCapError as e:
        LOG.error(f"[Credit Cap]: Account API Credit Cap Hit: {e}")
    except PlanAccessError as e:
        LOG.error(f"[Plan Access]: Account lacks privileges: {e}")
        
    
if __name__ == "__main__":
    asyncio.run(main())