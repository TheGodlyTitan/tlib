"""
Static checks for non-schema rules for data.
These rules define integrity within the API data.
When these are broken, they should be reported to the API maintainers.
"""

from __future__ import annotations

import asyncio
import logging
from typing import NamedTuple

from scrydex import Scrydex
from scrydex.utils import setup_logging
from scrydex.pokemon import PokemonExpansion


LOG = logging.getLogger(__name__)

MAX_CONCURRENT_REQUESTS = 5


class CountMismatch(NamedTuple):
    expansion_id: str
    name: str
    expected: int | None
    actual: int


async def expansion_total_matches_card_count() -> list[CountMismatch]:
    """
    Check that each expansion's advertised ``total`` equals the number of
    cards the API returns for that expansion.

    Mismatches are logged at WARNING level and returned.
    """
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

    async with Scrydex() as client:
        expansions = [e async for e in client.pokemon.get_all_expansions()]

        async def check(expansion: PokemonExpansion) -> CountMismatch | None:
            async with semaphore:
                cards = await client.pokemon.get_expansion_cards(expansion.id)
            if expansion.total == len(cards):
                return None
            return CountMismatch(
                expansion_id=expansion.id,
                name=expansion.name,
                expected=expansion.total,
                actual=len(cards),
            )

        results = await asyncio.gather(*(check(e) for e in expansions))

    failures = [r for r in results if r is not None]
    for failure in failures:
        LOG.warning(
            "Expansion %s (ID: %s): total=%s but API returned %s cards",
            failure.name,
            failure.expansion_id,
            failure.expected,
            failure.actual,
        )
    return failures

setup_logging(logging.WARNING)
asyncio.run(expansion_total_matches_card_count())