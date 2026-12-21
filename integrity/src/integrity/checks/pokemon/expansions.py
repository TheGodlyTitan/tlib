"""
Static checks for non-schema rules for data.
These rules define integrity within the API data.
When these are broken, they should be reported to the API maintainers.
"""

from __future__ import annotations

from scrydex import PokemonClient

from integrity.finding import Finding


async def check_expansions_total_matches_card_count(
    client: PokemonClient
) -> list[Finding]:
    """
    Check that each expansion's advertised ``total`` equals the number of
    cards the API returns for that expansion. 
    """
    findings: list[Finding] = []
    
    async for expansion in client.get_all_expansions():
        
        cards = await client.get_expansion_cards(expansion.id)
        count = len(cards)
        
        if expansion.total == count:
            return None
        
        else:
            findings.append(
                Finding(
message=(
                        "Expansion advertised total does not match "
                        "actual card count."
                    ),
                    entity_id=expansion.id,
                    expected=expansion.total,
                    actual=count,
                )
            )       
        
    return findings