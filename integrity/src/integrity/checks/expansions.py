from __future__ import annotations

from scrydex import Scrydex

from integrity.finding import Finding


async def check_expansions_total_matches_card_count(client: Scrydex) -> list[Finding]:
    """
    Check that each expansion's advertised total matches
    the number of cards returned for that expansion.
    """
    findings: list[Finding] = []

    namespaces = (
        client.pokemon,
        client.lorcana,
        client.mtg,
        client.gundam,
        client.onepiece,
        client.riftbound,
    )

    for namespace in namespaces:
        async for expansion in namespace.get_all_expansions():
            cards = await namespace.get_expansion_cards(expansion.id)
            count = len(cards)

            if expansion.total == count:
                continue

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