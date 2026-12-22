"""The cache: where it is, what is in it, and proving the second read is free.

Cold-cache cost: 1 credit. Warm: 0.

    python examples/03_cache.py
"""

from __future__ import annotations

import asyncio
import time

from scrydex_v1 import Scrydex
from scrydex_v1.cache import CacheConfig, CacheTier

CARD = "me2-125"


async def main(client: Scrydex) -> None:
    stats = await client.cache.stats()
    print(f"records       {stats['records']:,}")
    print(f"size on disk  {stats['size'] / 1_048_576:.1f} MiB")
    print(f"oldest entry  {stats['oldest_entry']}")

    # The first read may send. The second cannot: it is the same key, and
    # card data is in the tier that never expires.
    started = time.perf_counter()
    await client.pokemon.cards.get(CARD)
    first = time.perf_counter() - started

    started = time.perf_counter()
    await client.pokemon.cards.get(CARD)
    second = time.perf_counter() - started

    print(f"\nfirst read    {first * 1000:.1f} ms")
    print(f"second read   {second * 1000:.1f} ms")

    # hit_rate is this client's, counted since it was constructed. It is
    # not a lifetime figure for the database.
    stats = await client.cache.stats()
    print(f"hit rate      {stats['hit_rate']:.0%}")

    # A page and a record are different keys: a page row answers only a
    # page lookup. But a page also writes one row per card it carried, so
    # the cards inside it are reachable on their own.
    print("\npokemon/v1/cards/me2-125               <- a record")
    print("pokemon/v1/cards?page=1&page_size=100  <- a page")
    print("the page row serves the page; its cards have rows of their own.")

    await dataset(client)


async def dataset(client: Scrydex) -> None:
    """Filtering what is on disk. Nothing here sends anything, ever.

    What fills the rows this reads is a collection walk — see
    examples/02_walk_a_collection.py. On a cache that has never walked one,
    this prints a coverage of ``unknown``, which is the honest answer and
    half the point of the exercise.
    """
    result = await client.pokemon.cards.local(
        language="en", rarity="Rare Holo", sort="number", page_size=5
    )
    print(f"\nrarity='Rare Holo'  {result.total_count:,} on disk")
    for card in result.data:
        print(f"  {card.id:<12} {card.name}")

    # The coverage comes back attached to the rows rather than beside them,
    # because the rows alone are not an answer: 'partial' means the API has
    # more of these than you do.
    coverage = result.coverage
    print(f"coverage          {coverage.state}")
    if coverage.fraction is not None:
        print(
            f"of the catalogue  {coverage.fraction:.1%} "
            f"({coverage.records_held:,} of {coverage.total_count:,})"
        )

    # An undeclared column is refused rather than answered: hp is a field
    # of the model and not one of the table's columns.
    try:
        await client.pokemon.cards.local(hp="100")
    except ValueError as exc:
        print(f"\nrefused: {exc}")


async def clearing(client: Scrydex) -> None:
    """One selector per call. **This deletes rows.** Not called by main().

    No selector empties the cache. The return value is how many rows went.
    """
    print(await client.cache.clear(key=f"pokemon/v1/cards/{CARD}"))  # one entry
    print(await client.cache.clear(tier=CacheTier.SHORT))          # just prices
    print(await client.cache.clear(domain="pokemon"))              # one game
    print(await client.cache.clear())                              # everything

    # Two selectors is a ValueError rather than a guess at which you meant.
    try:
        await client.cache.clear(domain="pokemon", tier=CacheTier.LONG)
    except ValueError as exc:
        print(exc)


async def configured() -> None:
    """Putting the database somewhere else, and tuning the short tier.

    Not called by main() — it builds its own client, and **entering the
    context sends one request** to synchronise usage. Free, but a request.
    """
    cache = CacheConfig(
        path="./scrydex.db",
        short_ttl=600,                          # ten minutes, globally
        tier_overrides={"pokemon/cards": 86_400},  # one resource, by endpoint
    )
    async with Scrydex(cache=cache) as client:
        print(await client.cache.stats())

    # Off entirely. Every signature is identical: get() behaves as fetch(),
    # get(fallback=False) returns None, clear() returns 0, and no database
    # is opened. Note that the credit ledger then lives in memory only.
    async with Scrydex(cache=False) as client:
        print(client.cache.enabled)       # False


async def _run() -> None:
    async with Scrydex() as client:
        await main(client)


if __name__ == "__main__":
    asyncio.run(_run())
