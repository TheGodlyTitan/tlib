"""Buy records again, so the database is up to date.

A ``sync_`` call spends credits every time, unless ``max_age`` spares it.
``max_age`` counts age alone. Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID``
first.
"""
from __future__ import annotations
from datetime import timedelta
import asyncio

from scrydex import Scrydex, UnsupportedLanguageError
from scrydex.pokemon import Language


async def main() -> None:
    async with Scrydex() as client:
        # One expansion with its cards and sealed products. Leave out
        # `expansion_id` for the whole game, which costs far more.
        cards, expansions, products = await client.pokemon.sync_catalog(
            expansion_id="base1",
        )
        print(f"{cards} cards, {expansions} expansions, {products} products")

        # Nothing is bought if it was bought within a day.
        count = await client.pokemon.sync_cards(
            card_id="base1-4", max_age=timedelta(days=1),
        )
        print(f"{count} card bought")

        count = await client.pokemon.sync_expansions(language=Language.JAPANESE)
        print(f"{count} Japanese expansions")

        # Only Pokémon separates languages on the API.
        try:
            await client.lorcana.sync_cards(language=Language.JAPANESE)
        except UnsupportedLanguageError as e:
            print(e)


if __name__ == "__main__":
    asyncio.run(main())
