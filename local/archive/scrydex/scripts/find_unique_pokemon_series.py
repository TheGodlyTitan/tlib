"""
This script is used to capture all the unique expansion
series.
"""
from __future__ import annotations
import logging
import asyncio

from scrydex import (
    ScrydexConfig,
    PokemonClient
)
from scrydex.utils import setup_logging

LOG = logging.getLogger('scrydex.scripts')

setup_logging()

CONFIG = ScrydexConfig(
    db_path="scrydex.db",
    endpoint_ttl_seconds=0,
)
        

async def main() -> None:
    
    async with PokemonClient(CONFIG) as client:
        
        unique_series = set()
        
        async for card in client.get_all_cards():
            unique_series.add(card.expansion.series)
            
        for series in unique_series:
            print(series)
            
  
if __name__ == "__main__":
    asyncio.run(main())