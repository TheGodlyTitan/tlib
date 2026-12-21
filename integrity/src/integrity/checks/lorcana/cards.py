from __future__ import annotations
from collections import defaultdict

from scrydex.lorcana import (
    LorcanaClient,
)

from integrity.finding import Finding


async def check_card_id_uniqueness(
    client: LorcanaClient,
) -> list[Finding]:
    """
    Detect duplicate card IDs regardless of letter casing.
    """

    cards_by_id: dict[str, list[str]] = defaultdict(list)

    async for card in client.search_cards():
        cards_by_id[card.id.casefold()].append(card.id)

    findings: list[Finding] = []

    for normalized_id, card_ids in cards_by_id.items():
        if len(card_ids) < 2:
            continue

        findings.append(
            Finding(
                message=f"Duplicate card identifiers: {', '.join(card_ids)}.",
                entity_id=normalized_id,
                expected="Unique card identifier",
                actual=card_ids,
            )
        )

    return findings