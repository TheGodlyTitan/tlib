"""Collections: one page, every page, and one expansion's cards.

Cold-cache cost: 5 credits — three expansion pages, one cards page, one
expansion's first page of cards. Warm: 0.

Every page is one request and one credit, whatever it holds. That is the
API's pricing, not a setting, and it is the one thing to understand before
writing a loop over a collection.

    python examples/02_walk_a_collection.py
"""

from __future__ import annotations

import asyncio

from scrydex_v1 import Scrydex

# The corpus was captured with language=en, so these name it. In your own
# code you would more likely set language once on the client.
LANGUAGE = "en"


async def main(client: Scrydex) -> None:
    # all() sends NOTHING. It returns a lazy Collection.
    collection = client.pokemon.expansions.all(language=LANGUAGE)

    # Awaiting it gets one page — one request, one credit.
    page = await collection
    print(f"page {page.page} of {page.total_pages}")
    print(f"{page.count} records here, {page.total_count} in total\n")
    for expansion in page.data[:5]:
        print(f"  {expansion.id:<10} {expansion.name}")

    # A specific page, by number.
    last = await client.pokemon.expansions.all(language=LANGUAGE).page(
        page.total_pages
    )
    print(f"\nlast page carries {last.count} records")

    # Iterating walks every page in order. This is total_pages requests and
    # total_pages credits — 3 for expansions, 481 for the whole card
    # catalogue. Know the number before you write the loop.
    print(f"\nwalking all {page.total_count} expansions...")
    seen = 0
    async for _expansion in client.pokemon.expansions.all(language=LANGUAGE):
        seen += 1
    print(f"walked {seen}")

    # Cards within one expansion, which is its own endpoint rather than a
    # filter on the cards collection.
    base1 = await client.pokemon.cards.by_expansion("base1", language=LANGUAGE)
    print(f"\nbase1 holds {base1.total_count} cards; page 1 has {base1.count}")
    for card in base1.data[:5]:
        print(f"  {card.number:<5} {card.name}")

    # The whole card catalogue, one page of it. page_size defaults to 100,
    # which is also the maximum; anything outside 1..100 is a ValueError
    # raised locally, before a credit is spent.
    cards = await client.pokemon.cards.all(language=LANGUAGE)
    print(f"\n{cards.total_count:,} cards in total, so {cards.total_pages} pages")
    print(f"walking all of them would cost {cards.total_pages} credits")

    # sealed and listings are served per identifier, so they have no all().
    # This is an AttributeError from Python — no request, no credit.
    try:
        client.pokemon.sealed.all()          # type: ignore[attr-defined]
    except AttributeError as exc:
        print(f"\nno collection endpoint: {exc}")


async def _run() -> None:
    async with Scrydex() as client:
        await main(client)


if __name__ == "__main__":
    asyncio.run(_run())
