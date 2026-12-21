from __future__ import annotations
from collections import defaultdict

from scrydex import Scrydex

from integrity.finding import Finding


async def check_card_id_uniqueness(
    client: Scrydex,
) -> list[Finding]:
    """
    Detect duplicate card identifiers across all supported games,
    regardless of letter casing.
    """
    findings: list[Finding] = []

    namespaces = (
        ("pokemon", client.pokemon),
        ("lorcana", client.lorcana),
        ("mtg", client.mtg),
        ("gundam", client.gundam),
        ("onepiece", client.onepiece),
        ("riftbound", client.riftbound),
    )

    for tcg_name, namespace in namespaces:
        cards_by_id: dict[str, list[str]] = defaultdict(list)

        async for card in namespace.search_cards():
            cards_by_id[card.id.casefold()].append(card.id)

        for normalized_id, card_ids in cards_by_id.items():
            if len(card_ids) < 2:
                continue

            findings.append(
                Finding(
                    message="Duplicate card identifiers found (case-insensitive).",
                    domain=tcg_name,
                    entity_type="card",
                    entity_id=normalized_id,
                    expected="Unique card identifier",
                    actual=card_ids,
                )
            )

    return findings