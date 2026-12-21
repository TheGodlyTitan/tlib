"""Getting one record: get(), fetch(), and the difference that matters.

Cold-cache cost: 2 credits. Warm: 0.

    python examples/01_get_a_record.py
"""

from __future__ import annotations

import asyncio

from scrydex_v1 import Scrydex

CARD = "me2-125"
PRODUCT = "me1-s1"


async def main(client: Scrydex) -> None:
    # get() reads the cache first and falls back to the API. It is the one
    # to use. On a warm cache this sends nothing.
    card = await client.pokemon.cards.get(CARD)
    assert card is not None
    print(f"{card.id}  {card.name}")
    print(f"  supertype  {card.supertype}")
    print(f"  rarity     {card.rarity}")
    print(f"  hp         {card.hp}")
    print(f"  types      {', '.join(card.types)}")
    # images is a LIST: front, and a back if the card has one.
    for image in card.images:
        print(f"  {image.type:<9}  {image.small}")

    # Nested models come through as models, not dicts.
    for attack in card.attacks:
        print(f"  attack     {attack.name}")

    # fallback=False never sends. It answers out of the cache or returns
    # None, which is the only way get() returns None.
    missing = await client.pokemon.cards.get("no-such-card", fallback=False)
    print(f"\nnot in the cache, and nothing was sent: {missing}")

    # A sealed product. Same two methods, different model.
    product = await client.pokemon.sealed.get(PRODUCT)
    assert product is not None
    print(f"\n{product.id}  {product.name}  ({product.type})")


async def always_send(client: Scrydex) -> None:
    """fetch() ignores the cache entirely. **This sends a request.**

    Not called by main(). Use it when you specifically want a fresh
    response — a price that may have moved, say. refresh=False additionally
    leaves the cache untouched, for a one-off lookup that must not disturb
    a curated cache.
    """
    card = await client.pokemon.cards.fetch(CARD)
    print(f"fetched fresh: {card.name}")

    card = await client.pokemon.cards.fetch(CARD, refresh=False)
    print(f"fetched fresh, cache untouched: {card.name}")


async def _run() -> None:
    async with Scrydex() as client:          # credentials from the environment
        await main(client)


if __name__ == "__main__":
    asyncio.run(_run())
