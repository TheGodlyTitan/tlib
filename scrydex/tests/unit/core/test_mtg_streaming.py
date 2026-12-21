"""The MTG card catalogue, streamed: `async for`, not a list.

Offline. A hundred and one synthetic cards built over the one recorded MTG
payload, which is the smallest catalogue that needs a second page.
"""
from __future__ import annotations
import asyncio

import pytest

from scrydex.mtg import MTGNamespace
from scrydex.storage import ScrydexStorage

from support.payloads import payload

from support.fakes import FakeHTTP, fake_client


ALL_CARDS_PATH = "/magicthegathering/v1/cards"

CARD = payload("mtg/card")

CARDS = [{**CARD, "id": f"KTK-{n}"} for n in range(1, 102)]
IDS   = [card["id"] for card in CARDS]


@pytest.fixture
def namespace(db_path):
    storage = ScrydexStorage(db_path)
    # The real default TTL, in seconds.
    client = fake_client(
        storage, FakeHTTP(collections={ALL_CARDS_PATH: CARDS}), ttl=86400.0,
    )
    yield MTGNamespace(client)
    asyncio.run(storage.close())


async def _walk(cards, stop: int | None = None) -> list[str]:
    """The IDs an async iterator yields, abandoned after `stop` of them."""
    held: list[str] = []
    async for card in cards:
        held.append(card.id)
        if len(held) == stop:
            break
    return held


async def test_the_catalogue_is_yielded_a_card_at_a_time(namespace):
    assert (await _walk(namespace.get_all_cards())) == IDS
    # 101 cards at 100 a page is two requests, so two credits.
    assert namespace._client._http.paths == [ALL_CARDS_PATH] * 2


async def test_the_second_walk_is_served_from_storage(namespace):
    await _walk(namespace.get_all_cards())
    again = (await _walk(namespace.get_all_cards()))

    assert sorted(again) == sorted(IDS)
    paths = namespace._client._http.paths
    assert len(paths) == 2  # the second spent nothing


async def test_an_abandoned_walk_does_not_pass_for_the_whole_catalogue(namespace):
    assert (await _walk(namespace.get_all_cards(), stop=1)) == IDS[:1]

    # The page that card came from is written, but no coverage row claims
    # the catalogue is complete, so the next walk still finishes it.
    cards = namespace._cards._repository
    assert await cards.count_cards() == 100
    assert not await namespace._client._storage.coverage.is_complete(
        ALL_CARDS_PATH, 101,
    )
    assert (await _walk(namespace.get_all_cards())) == IDS


async def test_a_limited_storage_walk_closes_the_cursor(namespace):
    """The bug: a `limit` left the row stream open until the DB had closed."""
    await _walk(namespace.get_all_cards())  # fill storage, so the walk is local
    closed = False

    repository = namespace._cards._repository
    real       = repository.get_all_cards

    async def recording():
        nonlocal closed
        try:
            async for card in real():
                yield card
        finally:
            closed = True

    repository.get_all_cards = recording

    assert len(await _walk(namespace.get_all_cards(limit=5))) == 5
    assert closed
