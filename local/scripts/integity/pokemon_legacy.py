"""
Script to determain if there is a pattern to expansions
and the printed_total value.

Question it solves:
- Can we assume that expansions where a printed_total value is
null, are always promotional expansions.
"""
from __future__ import annotations
import logging
import asyncio

from scrydex import Scrydex
from scrydex.utils import setup_logging
from scrydex.pokemon import PokemonCard, PokemonExpansion, Supertype
from scrydex.query import missing, startswith, SearchResults, exact


setup_logging(logging.INFO)
LOG = logging.getLogger("scrydex.scripts")



    
async def check_if_expansions_null_printed_total_can_be_replaced_by_use_of_total() -> None:
    """
    Some expansions have `null` for `expansion.printed_total`, this was originally believed to be caused
    by promotional expansions. This is not the case. This checks to see if expansions where this is null
    can be seen as "complete" by using the `total` rather than `printed_total`
    
    Expansion: Southern Islands (ID: si_ja) | len(cards) does not match expansion.total.
    Expansion: Ruler of the Skies (ID: tcgp-B4) | len(cards) does not match expansion.total.
    Expansion: Deluxe Pack: Mega (ID: tcgp-B4b) | len(cards) does not match expansion.total.
    """
    async with Scrydex() as client:
        
        # Expansions with `null` printed_total:
        found = 0
        searched = 0
        async for expansion in client.pokemon.search_expansions(printed_total=missing()):
            searched += 1
            # Expansion has null for both total, and printed total. 
            if expansion.total is None:
                LOG.warning(f"Expansion: {expansion.name} (ID: {expansion.id}) | Has `None` as expansion.total value.")
                
            else:
                cards = await client.pokemon.get_expansion_cards(expansion.id)
                if len(cards) == expansion.total:
                    found += 1
                else:
                    LOG.error(f"Expansion: {expansion.name} (ID: {expansion.id}) | len(cards) does not match expansion.total.")

        LOG.info(f"Found: {found} / {searched}")
        
async def inspect_expansions_that_have_misleading_total_values() -> None:
    EXPANSION_IDS = [
        "si_ja",
        "tcgp-B4",
        "tcgp-B4b",
    ]
    async with Scrydex() as client:
        
        for id in EXPANSION_IDS:
            expansion = await client.pokemon.get_expansion(id)
            LOG.info(expansion.model_dump_json(indent=1))
        

    
async def main() -> None:
    #await check_if_expansions_null_printed_total_can_be_replaced_by_use_of_total()
    await inspect_expansions_that_have_misleading_total_values()
    
asyncio.run(main())