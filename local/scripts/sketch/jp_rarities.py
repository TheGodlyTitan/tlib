"""
Rarity can be either in English or another language.

"""

from __future__ import annotations
import logging
import asyncio


from scrydex import (
    PokemonClient,
    ScrydexConfig,
    CreditCapError,
    PlanAccessError,
)
from scrydex.pokemon import Rarity, LanguageCode
from scrydex.utils import setup_logging

LOG = logging.getLogger('scrydex.scripts')


async def rarity_integrity(client: PokemonClient) -> None:
    async for card in client.get_all_cards():
        if card.language_code == LanguageCode.ENGLISH:
            continue
        if card.rarity == "プロモ": continue # PROMO
        
        LOG.info(f"Card: {card.name} (ID: {card.id}) | Rarity: {card.rarity} ({card.rarity_code})")
            
              
async def main() -> None:
    setup_logging(logging.DEBUG)
    config = ScrydexConfig(db_path="scrydex.db")
    try:
        async with PokemonClient(config) as client:
            await rarity_integrity(client)
    except CreditCapError as e:
        LOG.error(f"[Credit Cap]: Account API Credit Cap Hit: {e}")
    except PlanAccessError as e:
        LOG.error(f"[Plan Access]: Account lacks privileges: {e}")
        
    
if __name__ == "__main__":
    asyncio.run(main())