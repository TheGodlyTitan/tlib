from __future__ import annotations

from scrydex.pokemon import (
    PokemonClient,
)

from integrity.finding import Finding
from integrity.utils import is_invalid_null


async def check_null_rarity_has_null_rarity_code(
    client: PokemonClient,
) -> list[Finding]:
    """
    Checks that any card with a `null` rarity value also has a 
    matching `null` rarity_code value.
    """
    findings = []

    async for card in client.search_cards(rarity=None):
        if card.rarity_code is None:
            continue
            
        findings.append(
            Finding(
                message="Rarity and rarity code are inconsistent.",
                entity_id=card.id,
                expected=None,
                actual={
                    "rarity": card.rarity,
                    "rarity_code": card.rarity_code,
                },
            )
        )
    return findings


async def check_rarity_null_representation(
    client: PokemonClient,
) -> list[Finding]:
    """
    Detect rarity fields containing string representations of null
    instead of an actual null value.

    Checks:
        - PokemonCard.rarity
        - Every translated PokemonCard.translation[*].rarity
    """
    findings: list[Finding] = []

    async for card in client.get_all_cards():
        rarity_fields: dict[str, object] = {
            "rarity": card.rarity,
        }

        for language_code, translation in (card.translation or {}).items():
            rarity_fields[f"translation.{language_code}.rarity"] = (
                translation.rarity
            )

        for field, value in rarity_fields.items():
            if not is_invalid_null(value):
                continue

            findings.append(
                Finding(
                    message=f"{field} contains a string representation of null.",
                    entity_id=card.id,
                    expected=None,
                    actual=value,
                )
            )

    return findings


async def check_evolves_from_type(
    client: PokemonClient,
) -> list[Finding]:
    """
    Detects cards where evolves_from is returned as a string
    instead of the expected list.
    """
    findings: list[Finding] = []

    async for card in client.get_all_cards():
        value = card.evolves_from

        if not isinstance(value, str):
            continue

        findings.append(
            Finding(
                message="evolves_from was returned as a string instead of a list.",
                entity_id=card.id,
                expected="list",
                actual="str",
            )
        )

    return findings