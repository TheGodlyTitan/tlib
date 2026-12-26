"""An answer is bought once, kept once bought, and never outlives an event."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from datetime import timedelta
import asyncio

import pytest

from scrydex import (
    Feature,
    LibraryError,
    ModelValidationError,
    Plan,
    PlanAccessError,
    PokemonClient,
    StorageError,
)
from scrydex.events import parse_event

from support.cases import without_includes
from support.deliveries import RAW_PRICES, delivery
from support.fake_api import FakeAPI

from .conftest import CARD, EXPANSION, buy, cards

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


CARD_ID = CARD["id"]
SET_ID  = EXPANSION["id"]
RECORD  = f"/pokemon/v1/cards/{CARD_ID}"
CARDS   = "/pokemon/v1/cards"
IN_SET  = f"/pokemon/v1/expansions/{SET_ID}/cards"

SHORT_LIVED = {"enabled": False, "entity_ttl": 0.3}


async def ids(records: Any) -> list[str]:
    """Return the ID of each record of a walk."""
    return [record.id async for record in records]


async def is_held(client: PokemonClient, scope: str) -> bool:
    """Return whether a collection counts as held whole."""
    return await client._runtime.storage.coverage.is_complete(scope, 10_000)


# ── Bought once ──────────────────────────────────────────────────────────────

async def test_tasks_that_want_one_answer_buy_it_once(
    client: PokemonClient, api: FakeAPI,
):
    await asyncio.gather(*(client.get_card(CARD_ID) for _ in range(5)))
    assert api.paths == [RECORD]

    api.requests.clear()
    await asyncio.gather(*(client.get_expansion_cards(SET_ID) for _ in "abc"))
    assert sorted(api.pages) == [1, 2, 3]


async def test_stored_pages_of_two_sizes_are_each_bought_again_once(
    client: PokemonClient, api: FakeAPI,
):
    # The collection grows after page 1, so page 1 is of another size.
    walk = client.get_all_cards()
    await anext(walk)
    api.served[CARDS] = cards(251)
    await ids(walk)
    storage = client._runtime.storage
    async with storage.transaction():
        await storage.execute("DELETE FROM scrydex_coverage")

    api.requests.clear()
    assert len(await ids(client.get_all_cards())) == 251
    assert api.pages == [1, 2, 3]


# ── Kept once bought ─────────────────────────────────────────────────────────

async def test_every_cancellation_waits_for_the_answer_to_be_stored(
    client: PokemonClient, monkeypatch: pytest.MonkeyPatch,
):
    responses = client._runtime.storage.responses
    upsert    = responses.upsert
    saving    = asyncio.Event()

    async def slow(response: Any) -> None:
        saving.set()
        await asyncio.sleep(0.02)
        await upsert(response)

    monkeypatch.setattr(responses, "upsert", slow)
    task = asyncio.create_task(client.get_card(CARD_ID))
    await saving.wait()
    for _ in range(3):
        task.cancel()
        await asyncio.sleep(0.005)
    with pytest.raises(asyncio.CancelledError):
        await task
    assert (await responses.totals())[0] == 1
    assert await client._cards._repository.count() == 1


async def test_an_answer_that_cannot_be_saved_raises_why(
    client: PokemonClient, monkeypatch: pytest.MonkeyPatch,
):
    async def full(response: Any) -> None:
        raise StorageError("the disk is full")

    monkeypatch.setattr(client._runtime.storage.responses, "upsert", full)
    with pytest.raises(StorageError, match="disk is full"):
        await client.get_card(CARD_ID)


async def test_closing_waits_for_an_answer_that_has_arrived(
    api: FakeAPI, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    settings = {"db_path": tmp_path / "cards.db"}
    client   = api.client(PokemonClient, storage=settings)
    storage  = client._runtime.storage
    send     = api.transport.send
    sent     = asyncio.Event()
    arrive   = asyncio.Event()

    async def held(request: Any) -> Any:
        sent.set()
        await arrive.wait()
        return await send(request)

    monkeypatch.setattr(api.transport, "send", held)
    reading = asyncio.create_task(client.get_card(CARD_ID))
    await sent.wait()
    async with storage.transaction():
        arrive.set()
        while not client._runtime.fetcher._saving:
            await asyncio.sleep(0)
        closing = asyncio.create_task(client.close())
        await asyncio.sleep(0.01)
    await closing
    assert (await reading).id == CARD_ID

    again = api.client(PokemonClient, storage=settings)
    await again.get_card(CARD_ID)
    await again.close()
    assert api.paths == [RECORD]


async def test_closing_waits_for_an_answer_about_to_be_stored(
    client: PokemonClient, monkeypatch: pytest.MonkeyPatch,
):
    fetcher = client._runtime.fetcher
    save    = fetcher._save
    arrived = asyncio.Event()

    async def later(*given: Any) -> Any:
        arrived.set()
        await asyncio.sleep(0.02)
        return await save(*given)

    monkeypatch.setattr(fetcher, "_save", later)
    buying = asyncio.create_task(buy(client, CARD_ID))
    await arrived.wait()
    await client.close()
    await buying


async def test_another_client_may_write_while_one_reads(
    api: FakeAPI, tmp_path: Path,
):
    settings = {"db_path": tmp_path / "cards.db"}
    reader   = api.client(PokemonClient, storage=settings)
    writer   = api.client(PokemonClient, storage=settings)
    await ids(reader.get_all_cards())
    walk = reader.get_all_cards()
    await anext(walk)
    await writer.get_card(CARD_ID)
    await walk.aclose()
    await reader.close()
    await writer.close()


async def test_a_file_another_client_holds_raises_a_storage_error(
    api: FakeAPI, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr("scrydex.storage.storage.LOCK_TIMEOUT", 0.05)
    settings = {"db_path": tmp_path / "cards.db"}
    one, two = (api.client(PokemonClient, storage=settings) for _ in "ab")
    await one._runtime.storage.connection()
    await two._runtime.storage.connection()
    async with one._runtime.storage.transaction():
        with pytest.raises(StorageError, match="locked"):
            await two.get_card(CARD_ID)
    await one.close()
    await two.close()


# ── Never older than an event ────────────────────────────────────────────────

@pytest.mark.parametrize("path, read", [
    (RECORD, lambda client, **want: client.get_card(CARD_ID, **want)),
    (IN_SET, lambda client, **want: client.get_expansion_cards(SET_ID, **want)),
])
async def test_an_answer_an_event_overtook_is_not_up_to_date(
    client:      PokemonClient,
    api:         FakeAPI,
    path:        str,
    read:        Any,
    monkeypatch: pytest.MonkeyPatch,
):
    api.served[path] = CARD if path == RECORD else [CARD]
    send  = api.transport.send
    event = parse_event(delivery(RAW_PRICES, SET_ID))

    async def overtaken(request: Any) -> Any:
        response = await send(request)
        await client.dispatch(event)
        return response

    monkeypatch.setattr(api.transport, "send", overtaken)
    await read(client, raw_prices=True)
    monkeypatch.undo()

    api.requests.clear()
    await read(client, graded_prices=True)
    assert api.paths == []
    await read(client, raw_prices=True)
    await read(client, raw_prices=True)
    assert api.paths == [path]


async def test_an_event_another_client_took_overtakes_an_answer_too(
    api:         FakeAPI,
    open_client: Callable[[], PokemonClient],
    monkeypatch: pytest.MonkeyPatch,
):
    reader, listener = open_client(), open_client()
    send  = api.transport.send
    event = parse_event(delivery(RAW_PRICES, SET_ID))

    async def overtaken(request: Any) -> Any:
        response = await send(request)
        await listener.dispatch(event)
        return response

    monkeypatch.setattr(api.transport, "send", overtaken)
    await reader.get_card(CARD_ID, raw_prices=True)
    monkeypatch.undo()

    api.requests.clear()
    await reader.get_card(CARD_ID, graded_prices=True)
    assert api.paths == []
    # What was asked for after the event is up to date.
    await reader.get_card(CARD_ID, raw_prices=True)
    await reader.get_card(CARD_ID, raw_prices=True)
    assert api.paths == [RECORD]


async def test_marks_are_replaced_and_not_added_to(
    client: PokemonClient, api: FakeAPI,
):
    storage = client._runtime.storage
    event   = parse_event(delivery(RAW_PRICES, SET_ID))
    before  = [await storage.marks.last()]
    for _ in range(3):
        await client.dispatch(event)
        before.append(await storage.marks.last())
    assert before == sorted(set(before))
    assert await storage.scalar("SELECT count(*) FROM scrydex_marks") == 1


# ── What counts as held ──────────────────────────────────────────────────────

async def test_other_fresh_cards_do_not_complete_an_expired_collection(
    api: FakeAPI,
):
    api.served[CARDS] = cards(2)
    late = cards(2, 10)
    for card in late:
        api.served[f"{CARDS}/{card["id"]}"] = card
    client = api.client(PokemonClient, storage=SHORT_LIVED)
    assert len(await ids(client.get_all_cards())) == 2

    await asyncio.sleep(0.4)
    api.served[CARDS] = cards(2) + late
    for card in late:
        await client.get_card(card["id"])
    assert len(await ids(client.get_all_cards())) == 4
    await client.close()


async def test_a_collection_that_shrinks_during_a_walk_is_not_held(
    api: FakeAPI, open_client: Callable[[], PokemonClient],
):
    client = open_client()
    walk   = client.get_all_cards()
    await anext(walk)
    # Every later card moves up by one, so card 100 is on no page read.
    del api.served[CARDS][0]
    assert "card-0100" not in await ids(walk)
    assert await client.storage.coverage() == []

    # So a sync is not spared, and finds it.
    assert await client.sync_cards(max_age=timedelta(days=1)) == 249
    assert "card-0100" in await ids(client.get_all_cards())
    assert len(await client.storage.coverage()) == 1


async def test_a_walk_that_starts_again_forgets_that_the_total_fell(
    api: FakeAPI, open_client: Callable[[], PokemonClient],
):
    client = open_client()
    api.served[CARDS] = cards(399)
    pages = client._cards._api
    await client._runtime.fetcher.buy(
        pages.page_request(3, 100, include=client._cards.INCLUDE),
        repository=client._cards._repository,
    )

    # Page 2 says the total fell, page 3 is stored, and page 4 is of another
    # size than page 3.
    api.served[CARDS] = cards(400)
    api.requests.clear()
    given = []
    async for card in client.get_all_cards():
        given.append(card.id)
        api.served[CARDS] = cards(399 if len(given) < 201 else 398)
    assert api.pages == [1, 2, 4, 1, 2, 3]
    assert len(set(given)) == len(given) == 398
    assert len(await client.storage.coverage()) == 1


@pytest.mark.parametrize("limit", [None, 249])
async def test_a_search_whose_matches_shrink_is_not_complete(
    client: PokemonClient, api: FakeAPI, limit: int | None,
):
    found = client.search_cards(name="x", local=False, limit=limit)
    walk  = aiter(found)
    await anext(walk)
    del api.served[CARDS][0]
    assert len(await ids(walk)) == 248
    assert found.complete is False


async def test_a_page_just_bought_is_not_bought_again_when_a_walk_restarts(
    client: PokemonClient, api: FakeAPI,
):
    await anext(client.get_all_cards())
    api.served[CARDS] = cards(251)
    api.requests.clear()
    assert len(await ids(client.get_all_cards())) == 251
    # Page 1 was stored, page 2 shows that it is out of date.
    assert api.pages == [2, 1, 3]
    assert (await client.storage.coverage())[0].complete


async def test_a_page_another_walk_just_bought_is_not_bought_again(
    client: PokemonClient, api: FakeAPI,
):
    walk = client.get_all_cards()
    await anext(walk)
    api.served[CARDS] = cards(251)
    assert len(await ids(client.get_all_cards())) == 251
    api.requests.clear()
    assert len(await ids(walk)) == 250   # and the first, taken above
    assert api.pages == []


# ── No longer held ───────────────────────────────────────────────────────────

async def test_a_record_that_cannot_be_a_row_ends_that_a_collection_is_held(
    open_client: Callable[..., PokemonClient], api: FakeAPI,
):
    client = open_client()
    await client.sync_cards(expansion_id=SET_ID)
    assert await is_held(client, IN_SET)

    odd = {**cards(1, 900)[0], "expansion": None}
    api.served[IN_SET] = [*cards(250), odd]
    assert await client.sync_cards(expansion_id=SET_ID) == 250
    assert not await is_held(client, IN_SET)


async def test_a_sync_that_missed_a_new_record_ends_that_it_is_held(
    open_client: Callable[..., PokemonClient],
    api:         FakeAPI,
    monkeypatch: pytest.MonkeyPatch,
):
    client = open_client()
    await client.sync_cards()
    answer = api.transport.fallback

    def grows(request: Any) -> Any:
        response = answer(request)
        api.served[CARDS] = [*cards(1, 900), *cards(250)]
        return response

    monkeypatch.setattr(api.transport, "fallback", grows)
    assert await client.sync_cards() == 250
    assert not await is_held(client, CARDS)
    assert "card-0900" in await ids(client.get_all_cards())


async def test_a_sync_that_saw_the_total_fall_ends_that_it_is_held(
    open_client: Callable[..., PokemonClient],
    api:         FakeAPI,
    monkeypatch: pytest.MonkeyPatch,
):
    client = open_client()
    await client.sync_cards()
    answer = api.transport.fallback

    def shrinks(request: Any) -> Any:
        response = answer(request)
        api.served[CARDS] = cards(249, 1)
        return response

    monkeypatch.setattr(api.transport, "fallback", shrinks)
    await client.sync_cards()
    assert not await is_held(client, CARDS)


async def test_an_older_walk_does_not_undo_a_newer_sync(
    open_client: Callable[..., PokemonClient], api: FakeAPI,
):
    client  = open_client()
    storage = client._runtime.storage
    await ids(client.get_all_cards(limit=1))
    async with storage.transaction():
        for table in ("scrydex_responses", "scrydex_pokemon_cards"):
            await storage.execute(
                f"UPDATE {table} SET fetched_at = '2020-01-01T00:00:00+00:00'",
            )

    walk = client.get_all_cards()
    await anext(walk)
    assert await client.sync_cards() == 250
    await ids(walk)
    api.requests.clear()
    assert await client.sync_cards(max_age=timedelta(hours=1)) == 0
    assert api.pages == []
    assert (await client.storage.coverage())[0].synced_at.year > 2020


async def test_a_limit_counts_only_the_records_that_are_still_there(
    client: PokemonClient, api: FakeAPI,
):
    await client.search_cards(local=False, name="M", limit=100).to_list()
    api.served[CARDS] = cards(249, 1)
    results = client.search_cards(local=False, name="M", limit=249)
    found   = {card.id for card in await results.to_list()}
    # The first card has gone, and the last was never reached.
    assert "card-0000" in found and "card-0249" not in found
    assert not results.complete


async def test_an_empty_collection_expires(api: FakeAPI):
    api.served[IN_SET] = []
    client = api.client(PokemonClient, storage=SHORT_LIVED)
    assert await client.get_expansion_cards(SET_ID) == []
    assert await client.get_expansion_cards(SET_ID) == []
    assert len(api.requests) == 1

    await asyncio.sleep(0.4)
    api.served[IN_SET] = cards(2)
    assert len(await client.get_expansion_cards(SET_ID)) == 2
    await client.close()


async def test_a_card_that_lost_a_feature_is_bought_again(
    client: PokemonClient, api: FakeAPI,
):
    api.served[CARDS] = cards(3)
    await ids(client.get_all_cards())

    # Bought again on a plan that serves less.
    api.served[f"{CARDS}/card-0000"] = without_includes(cards(1)[0])
    client._runtime.access.plan = Plan.STARTER
    await buy(client, "card-0000")
    with pytest.raises(PlanAccessError):
        await ids(client.get_all_cards(graded_prices=True))

    client._runtime.access.plan = Plan.GROWTH
    api.requests.clear()
    async for card in client.get_all_cards(graded_prices=True):
        assert any(variant.prices for variant in card.variants)
    assert api.paths == [CARDS]


async def test_a_collection_cleared_during_a_walk_is_not_held(
    client: PokemonClient,
):
    walk = client.get_all_cards()
    await anext(walk)
    await client.storage.clear()
    assert len(await ids(walk)) == 249
    assert await client.storage.coverage() == []


async def test_a_list_in_place_of_a_card_fails_the_same_way_twice(
    client: PokemonClient, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    answers = api.transport.fallback
    monkeypatch.setattr(api.transport, "fallback", lambda request: (
        api._answer(request, 200, {"data": cards(2)})
        if request.url.endswith("/odd") else answers(request)
    ))
    for _ in range(2):
        with pytest.raises(ModelValidationError):
            await client.get_card("odd")


# ── Rows read while others are written ───────────────────────────────────────

async def test_a_card_that_moves_is_given_once(
    client: PokemonClient, api: FakeAPI,
):
    await ids(client.get_all_cards())
    given = []
    async for card in client.get_all_cards():
        given.append(card.id)
        if len(given) <= 3:
            api.served[f"{CARDS}/{card.id}"] = {
                **CARD, "id": card.id, "expansion_sort_order": 9_000,
            }
            await buy(client, card.id)
    assert len(given) == len(set(given)) == 250


async def test_the_file_can_be_vacuumed_during_a_walk(client: PokemonClient):
    await ids(client.get_all_cards())
    walk = client.get_all_cards()
    await anext(walk)
    await client.storage.vacuum()
    await walk.aclose()


# ── A closed client ──────────────────────────────────────────────────────────

async def test_a_closed_client_refuses_everything(api: FakeAPI):
    client = api.client(PokemonClient)
    await ids(client.get_all_cards())
    held, left = client.get_all_cards(), client.get_all_cards()
    await anext(held)
    await anext(left)
    await client.close()
    with pytest.raises(LibraryError, match="closed"):
        await ids(held)
    await left.aclose()

    with pytest.raises(LibraryError, match="closed"):
        async with client:
            pass
    with pytest.raises(LibraryError, match="closed"):
        await client.require(Feature.RAW_PRICES)
