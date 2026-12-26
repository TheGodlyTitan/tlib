"""Collections: pages bought whole, kept, and answered from storage."""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from scrydex import (
    APIError,
    ModelValidationError,
    NotFoundError,
    PlanAccessError,
    PokemonClient,
)
from scrydex.account import Feature
from scrydex.lib import TCG

from support.cases import without_includes
from support.fake_api import FakeAPI
from unit.resources.conftest import CARD, EXPANSION, buy, cards

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


CARDS           = "/pokemon/v1/cards"
EXPANSIONS      = "/pokemon/v1/expansions"
EXPANSION_ID    = EXPANSION["id"]
EXPANSION_CARDS = f"{EXPANSIONS}/{EXPANSION_ID}/cards"


async def ids(records: AsyncIterator, stop: int | None = None) -> list[str]:
    """Return the IDs yielded, abandoning the walk after `stop` of them."""
    found: list[str] = []
    async for record in records:
        found.append(record.id)
        if len(found) == stop:
            break
    return found


async def is_covered(client: PokemonClient, scope: str = CARDS) -> bool:
    """Return whether a collection is recorded as held whole."""
    return await client._runtime.storage.coverage.is_complete(scope, 10**9)


async def prices_change(client: PokemonClient) -> None:
    """Do to the database what a raw price event does."""
    storage, stale = client._runtime.storage, (Feature.RAW_PRICES,)
    async with storage.transaction():
        await client._cards._repository.mark_stale([EXPANSION_ID], stale)
        await storage.coverage.mark_stale(TCG.POKEMON, [EXPANSION_ID], stale)


# ── What a walk costs ────────────────────────────────────────────────────────

async def test_a_catalogue_is_bought_once(client: PokemonClient, api: FakeAPI):
    first = await ids(client.get_all_cards())
    assert first == [card["id"] for card in cards(250)]
    assert api.requests == [
        (CARDS, {
            "page": str(n), "page_size": "100", "include": "prices,pop_reports",
        })
        for n in (1, 2, 3)
    ]

    # The rows alone answer the second time.
    storage = client._runtime.storage
    async with storage.transaction():
        await storage.execute("DELETE FROM scrydex_responses")
    assert await ids(client.get_all_cards(graded_prices=True)) == first
    assert await ids(client.get_all_cards(limit=3)) == first[:3]
    assert len(api.requests) == 3


async def test_expansions_are_bought_once(client: PokemonClient, api: FakeAPI):
    first = await ids(client.get_all_expansions())
    assert len(first) == 101
    assert await ids(client.get_all_expansions()) == first
    assert api.requests == [
        (EXPANSIONS, {"page": str(n), "page_size": "100"}) for n in (1, 2)
    ]


async def test_an_expansion_is_bought_once(client: PokemonClient, api: FakeAPI):
    first = await client.get_expansion_cards(EXPANSION_ID)
    assert await client.get_expansion_cards(EXPANSION_ID) == first
    assert await client.get_expansion_cards(EXPANSION_ID, limit=2) == first[:2]
    assert api.paths == [EXPANSION_CARDS] * 3

    # One expansion is not the catalogue, and carries no other expansions.
    assert not await is_covered(client)
    assert not await is_covered(client, EXPANSIONS)


@pytest.mark.parametrize("limit, pages", [(1, 1), (100, 1), (101, 2)])
async def test_a_limit_buys_whole_pages(
    client: PokemonClient, api: FakeAPI, limit: int, pages: int,
):
    assert len(await ids(client.get_all_cards(limit))) == limit
    assert len(api.requests) == pages
    assert await client._cards._repository.count() == pages * 100
    assert not await is_covered(client)


@pytest.mark.parametrize("limit", [0, -1])
async def test_a_limit_below_one_costs_nothing(
    client: PokemonClient, api: FakeAPI, limit: int,
):
    with pytest.raises(ValueError, match="at least 1"):
        await ids(client.get_all_cards(limit))
    with pytest.raises(ValueError, match="at least 1"):
        await client.get_expansion_cards(EXPANSION_ID, limit=limit)
    assert api.requests == []


async def test_an_abandoned_walk_resumes_on_the_pages_it_bought(
    client: PokemonClient, api: FakeAPI,
):
    assert len(await ids(client.get_all_cards(), stop=1)) == 1
    assert not await is_covered(client)
    assert len(await ids(client.get_all_cards())) == 250
    assert api.pages == [1, 2, 3]


async def test_an_unknown_expansion_is_not_found(client: PokemonClient):
    with pytest.raises(NotFoundError):
        await client.get_expansion_cards("nowhere")


async def test_an_empty_collection_is_held(client: PokemonClient, api: FakeAPI):
    api.served[EXPANSION_CARDS] = []
    for _ in range(2):
        assert await client.get_expansion_cards(EXPANSION_ID) == []
    assert len(api.requests) == 1


async def test_a_plan_is_checked_before_a_page_is_bought(api: FakeAPI):
    async with api.client(PokemonClient, plan="starter") as client:
        with pytest.raises(PlanAccessError):
            await ids(client.get_all_cards(pop_reports=True))
    assert api.requests == []


# ── Pages that are not as expected ───────────────────────────────────────────

async def test_one_bad_record_does_not_cost_its_page(
    client: PokemonClient, api: FakeAPI,
):
    held    = cards(150)
    held[1] = {**held[1], "name": None}
    held[2] = {**held[2], "expansion": None}
    api.served[CARDS] = held

    with pytest.raises(ModelValidationError):
        await ids(client.get_all_cards())
    # The third cannot be a row. The other 99 are.
    assert await client._cards._repository.count() == 99
    assert (await client.get_card("card-0099")).id == "card-0099"
    assert api.pages == [1]


async def test_a_record_that_cannot_be_a_row_costs_nothing_again(
    client: PokemonClient, api: FakeAPI,
):
    held     = cards(3)
    held[2] |= {"id": "\ud800"}
    api.served[CARDS] = held
    for _ in range(2):
        assert await ids(client.get_all_cards()) == [
            "card-0000", "card-0001", "\ud800",
        ]
    assert api.pages == [1]
    assert not await is_covered(client)


async def test_a_short_page_does_not_end_the_walk(
    client: PokemonClient, monkeypatch: pytest.MonkeyPatch, api: FakeAPI,
):
    # The API may cap a page below the size asked for.
    def capped(request, answer=api.__call__):
        params = tuple(
            (name, "40" if name == "page_size" else value)
            for name, value in request.params
        )
        return answer(type(request)(request.method, request.url, params))

    monkeypatch.setattr(api.transport, "fallback", capped)
    assert len(await ids(client.get_all_cards())) == 250
    assert api.pages == [1, 2, 3, 4, 5, 6, 7]
    assert await is_covered(client)


async def test_an_answer_that_is_not_a_page_is_an_error(
    client: PokemonClient, api: FakeAPI,
):
    api.served[CARDS] = {"id": "x"}
    for _ in range(2):
        with pytest.raises(APIError, match="not a page"):
            await ids(client.get_all_cards())
    # Nothing in it is worth keeping it for.
    assert len(api.requests) == 2


# ── A collection that changes ────────────────────────────────────────────────

async def test_a_record_seen_twice_is_given_once(
    client: PokemonClient, api: FakeAPI,
):
    walk  = client.get_all_cards()
    found = [(await anext(walk)).id]
    # Added at the front, so the last of page one is also first on page two.
    api.served[CARDS] = [cards(1, 900)[0], *api.served[CARDS]]
    found += await ids(walk)

    assert len(found) == len(set(found)) == 250
    assert "card-0900" not in found
    assert not await is_covered(client)


async def test_a_collection_that_grew_is_bought_again_not_stitched(
    client: PokemonClient, api: FakeAPI,
):
    await ids(client.get_all_cards(), stop=1)
    api.served[CARDS] = [cards(1, 900)[0], *api.served[CARDS]]

    found = await ids(client.get_all_cards())
    assert sorted(found) == sorted(card["id"] for card in api.served[CARDS])
    # Page 2 showed the change, and was not bought a second time.
    assert api.pages == [1, 2, 1, 3]
    assert await is_covered(client)


async def test_stale_prices_are_bought_again(
    client: PokemonClient, api: FakeAPI,
):
    await ids(client.get_all_cards())
    await prices_change(client)

    await ids(client.get_all_cards())
    assert len(api.requests) == 3
    await ids(client.get_all_cards(raw_prices=True))
    assert api.pages == [1, 2, 3] * 2
    await ids(client.get_all_cards(raw_prices=True))
    assert len(api.requests) == 6


async def test_an_event_during_a_walk_is_not_forgotten(
    client: PokemonClient, api: FakeAPI,
):
    walk = client.get_all_cards(raw_prices=True)
    await anext(walk)
    await prices_change(client)
    await ids(walk)

    # The first page is out of date, and the other two are not.
    await ids(client.get_all_cards(raw_prices=True))
    assert api.pages == [1, 2, 3, 1]


async def test_cards_without_prices_are_not_bought_for_ever(
    client: PokemonClient, api: FakeAPI,
):
    api.served[CARDS] = [without_includes(card) for card in cards(5)]
    for _ in range(3):
        await ids(client.get_all_cards(graded_prices=True, pop_reports=True))
    assert len(api.requests) == 1


async def test_a_newer_row_is_given_in_place_of_a_stored_page(
    client: PokemonClient, api: FakeAPI,
):
    await ids(client.get_all_cards(), stop=1)
    await buy(client, CARD["id"])
    api.served[f"{CARDS}/card-0000"] = {**cards(1)[0], "name": "Newer"}
    await buy(client, "card-0000")

    assert (await anext(client.get_all_cards())).name == "Newer"
    assert api.paths.count(CARDS) == 1


async def test_a_walk_can_pass_a_thousand_pages(
    client: PokemonClient, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr("scrydex.fetch.page_walk.PAGE_SIZE", 1)
    api.served[EXPANSIONS] = [
        {**EXPANSION, "id": f"set-{n:04}"} for n in range(1_005)
    ]
    assert len(await ids(client.get_all_expansions())) == 1_005
