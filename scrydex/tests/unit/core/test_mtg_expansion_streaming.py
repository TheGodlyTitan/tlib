"""The MTG expansion collection, streamed: `async for`, not a list.

Offline. A hundred and one synthetic expansions built over the one
recorded MTG payload, which is the smallest collection that needs a
second page.
"""
from __future__ import annotations
import asyncio

import pytest

from scrydex.mtg import MTGNamespace
from scrydex.storage import ScrydexStorage

from support.payloads import payload

from support.fakes import FakeHTTP, fake_client


ALL_EXPANSIONS_PATH = "/magicthegathering/v1/expansions"

EXPANSION = payload("mtg/card")["expansion"]

EXPANSIONS = [{**EXPANSION, "id": f"KTK{n:03d}"} for n in range(1, 102)]
IDS        = [expansion["id"] for expansion in EXPANSIONS]


@pytest.fixture
def namespace(db_path):
    storage = ScrydexStorage(db_path)
    # The real default TTL, in seconds.
    client = fake_client(
        storage, FakeHTTP(collections={ALL_EXPANSIONS_PATH: EXPANSIONS}), ttl=86400.0,
    )
    yield MTGNamespace(client)
    asyncio.run(storage.close())


async def _walk(expansions, stop: int | None = None) -> list[str]:
    """The IDs an async iterator yields, abandoned after `stop` of them."""
    held: list[str] = []
    async for expansion in expansions:
        held.append(expansion.id)
        if len(held) == stop:
            break
    return held


async def test_the_collection_is_yielded_an_expansion_at_a_time(namespace):
    assert (await _walk(namespace.get_all_expansions())) == IDS
    # 101 expansions at 100 a page is two requests, so two credits.
    assert namespace._client._http.paths == [ALL_EXPANSIONS_PATH] * 2


async def test_the_second_walk_is_served_from_storage(namespace):
    await _walk(namespace.get_all_expansions())
    again = (await _walk(namespace.get_all_expansions()))

    assert sorted(again) == sorted(IDS)
    paths = namespace._client._http.paths
    assert len(paths) == 2  # the second spent nothing


async def test_an_abandoned_walk_does_not_pass_for_the_whole_collection(namespace):
    assert (await _walk(namespace.get_all_expansions(), stop=1)) == IDS[:1]

    # The page that expansion came from is written, but no coverage row
    # claims the collection is complete, so the next walk still finishes it.
    expansions = namespace._expansions._repository
    assert len(await expansions.get_all_expansions()) == 100
    assert not await namespace._client._storage.coverage.is_complete(
        ALL_EXPANSIONS_PATH, 101,
    )
    assert (await _walk(namespace.get_all_expansions())) == IDS
