"""
This tool is to find translations for pokemon enum members.

The Problem
-----------
A Non-english pokemon card includes the local langauge for there
datapoints
    - Subtypes
    - Rarities
    - Etc.


"""
from __future__ import annotations
import logging
import asyncio

from scrydex import LocalScrydex, ScrydexLocalConfig
from scrydex.pokemon import PokemonCard


LOG = logging.getLogger("tools.pokemon_translations")
config = ScrydexLocalConfig(db_path="scrydex.db")


async def main() -> None:
    
    async with LocalScrydex(config) as client:
        
        async for card in client.pokemon.get_all_cards():
            if card.translation is None:
                LOG.info(f"Skipping {card.id} - No Translation")
                continue
            translate_rarity(card)
            

def translate_rarity(card: PokemonCard) -> None:
    LOG.info(f"English: {card.rarity}")
    for key, value in card.translation.items():
        LOG.info(f"{key}: {value.rarity}")

if __name__ == "__main__":
    asyncio.run(main())