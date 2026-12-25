"""One record by ID: the row first, then the stored body, then a credit."""
from __future__ import annotations
import asyncio

import pytest

from scrydex import (
    LibraryError,
    ModelValidationError,
    NotFoundError,
    PlanAccessError,
    PokemonClient,
)
from scrydex.account import Feature

from support.cases import with_includes, without_includes
from support.fake_api import FakeAPI
from support.payloads import payload


CARD = with_includes(payload("card"))
PATH = f"/pokemon/v1/cards/{CARD["id"]}"
KEY  = f"{PATH}?include=prices%2Cpop_reports"

EXPANSION_ID   = CARD["expansion"]["id"]
EXPANSION_PATH = f"/pokemon/v1/expansions/{EXPANSION_ID}"


async def forget(client: PokemonClient, table: str) -> None:
    """Delete every row of one table."""
    storage = client._runtime.storage
    async with storage.transaction():
        await storage.execute(f"DELETE FROM {table}")


async def mark_stale(client: PokemonClient, *features: Feature) -> None:
    """Do to the rows what an event saying they changed does."""
    async with client._runtime.storage.transaction():
        await client._cards._repository.mark_stale([EXPANSION_ID], features)


# ── What costs a credit ──────────────────────────────────────────────────────

async def test_a_record_is_bought_once(client: PokemonClient, api: FakeAPI):
    first = await client.get_card(CARD["id"], graded_prices=True)
    assert first == await client.get_card(
        CARD["id"], raw_prices=True, pop_reports=True,
    )
    assert api.requests == [(PATH, {"include": "prices,pop_reports"})]


async def test_a_card_brings_its_expansion(client: PokemonClient, api: FakeAPI):
    await client.get_card(CARD["id"])
    assert (await client.get_expansion(EXPANSION_ID)).id == EXPANSION_ID
    assert api.paths == [PATH]


async def test_an_expansion_asks_for_nothing_extra(
    client: PokemonClient, api: FakeAPI,
):
    await client.get_expansion(EXPANSION_ID)
    assert api.requests == [(EXPANSION_PATH, {})]


@pytest.mark.parametrize("table", [
    "scrydex_responses", "scrydex_pokemon_cards",
])
async def test_a_row_or_a_body_alone_answers(
    client: PokemonClient, api: FakeAPI, table: str,
):
    bought = await client.get_card(CARD["id"])
    await forget(client, table)
    assert await client.get_card(CARD["id"]) == bought
    assert len(api.requests) == 1


async def test_a_stale_price_is_bought_again(
    client: PokemonClient, api: FakeAPI,
):
    # SDK-01: the old SDK answers with the body from before the event.
    await client.get_card(CARD["id"], raw_prices=True)
    await mark_stale(client, Feature.RAW_PRICES)
    api.served[PATH] = {**CARD, "name": "Changed"}

    assert (await client.get_card(CARD["id"])).name == CARD["name"]
    assert len(api.requests) == 1
    current = await client.get_card(CARD["id"], raw_prices=True)
    assert current.name == "Changed"
    await client.get_card(CARD["id"], raw_prices=True)
    assert len(api.requests) == 2


@pytest.mark.parametrize("setting", ["entity_ttl", "endpoint_ttl"])
async def test_an_expired_answer_is_bought_again(api: FakeAPI, setting: str):
    client = api.client(
        PokemonClient, storage={"enabled": False, setting: 0.05},
    )
    async with client:
        await client.get_card(CARD["id"])
        await asyncio.sleep(0.1)
        await client.get_card(CARD["id"])
    # A row outlives its body, which is only read when there is no row.
    assert len(api.requests) == (2 if setting == "entity_ttl" else 1)


async def test_a_card_without_prices_is_not_bought_for_ever(
    client: PokemonClient, api: FakeAPI,
):
    # The plan serves graded prices, and nobody has graded this card.
    api.served[PATH] = without_includes(CARD)
    for _ in range(3):
        await client.get_card(CARD["id"], graded_prices=True, pop_reports=True)
    assert len(api.requests) == 1


async def test_a_card_known_by_another_id_is_bought_once(
    client: PokemonClient, api: FakeAPI,
):
    api.served["/pokemon/v1/cards/ALIAS"] = CARD
    for _ in range(2):
        assert (await client.get_card("ALIAS")).id == CARD["id"]
    assert len(api.requests) == 1


# ── What is refused ──────────────────────────────────────────────────────────

async def test_a_missing_record_is_not_remembered(
    client: PokemonClient, api: FakeAPI,
):
    for _ in range(2):
        with pytest.raises(NotFoundError) as caught:
            await client.get_card("no/such")
    assert (caught.value.resource, caught.value.id) == ("cards", "no/such")
    assert len(api.requests) == 2


async def test_a_plan_is_checked_only_before_buying(api: FakeAPI):
    async with api.client(PokemonClient, plan="starter") as client:
        with pytest.raises(PlanAccessError):
            await client.get_card(CARD["id"], graded_prices=True)
        assert api.requests == []

        await client.get_card(CARD["id"], raw_prices=True)
        # The recorded card carries graded prices, so its row answers.
        await client.get_card(CARD["id"], graded_prices=True)
        assert len(api.requests) == 1


@pytest.mark.parametrize("change", [
    {"name": None},
    # This one cannot be a row either.
    {"expansion_sort_order": None},
])
async def test_a_record_the_models_reject_is_kept_and_paid_for_once(
    client: PokemonClient, api: FakeAPI, change: dict[str, None],
):
    api.served[PATH] = {**CARD, **change}
    for _ in range(2):
        with pytest.raises(ModelValidationError):
            await client.get_card(CARD["id"])
    assert len(api.requests) == 1
    assert await client._runtime.storage.responses.get(KEY) is not None


async def test_an_empty_id_is_refused(client: PokemonClient, api: FakeAPI):
    with pytest.raises(LibraryError):
        await client.get_card("")
    assert api.requests == []


# ── Tasks ────────────────────────────────────────────────────────────────────

async def test_a_cancelled_caller_still_keeps_what_was_paid_for(
    client: PokemonClient, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    storage = client._runtime.storage
    upsert  = storage.responses.upsert
    saving  = asyncio.Event()

    async def slow(response):
        saving.set()
        await asyncio.sleep(0.01)
        await upsert(response)

    monkeypatch.setattr(storage.responses, "upsert", slow)
    task = asyncio.create_task(client.get_card(CARD["id"]))
    await saving.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert (await client.get_card(CARD["id"])).id == CARD["id"]
    assert len(api.requests) == 1


async def test_many_tasks_can_read_at_once(client: PokemonClient, api: FakeAPI):
    found = await asyncio.gather(*(
        call
        for _ in range(5)
        for call in (
            client.get_card(CARD["id"]),
            client.get_expansion(EXPANSION_ID),
            client.get_expansion_cards(EXPANSION_ID),
        )
    ))
    assert len(found) == 15
    assert await client._cards._repository.count() == 251
