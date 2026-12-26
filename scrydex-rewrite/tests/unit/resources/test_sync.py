"""What a sync buys again, and what `max_age` spares."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from datetime import timedelta

import pytest

from scrydex import (
    LocalOnlyError,
    ModelValidationError,
    NotFoundError,
    Plan,
    PlanAccessError,
    PokemonClient,
    StorageRequiredError,
    SyncResult,
    UnsupportedLanguageError,
    mtg,
)
from scrydex.events import parse_event
from scrydex.pokemon import Language, LanguageCode

from support.deliveries import RAW_PRICES, delivery
from support.payloads import payload

from .conftest import CARD, EXPANSION, cards

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path
    from support.fake_api import FakeAPI


CARD_ID = CARD["id"]
SET_ID  = EXPANSION["id"]
BASE    = "/pokemon/v1"
PRODUCT = payload("product")

DAY     = timedelta(days=1)
NOTHING = timedelta(0)


@pytest.fixture
async def client(api: FakeAPI, tmp_path: Path) -> AsyncIterator[PokemonClient]:
    """A client with a database, since a sync refuses to run without one."""
    products = [{**PRODUCT, "id": f"p{n}"} for n in range(101)]
    api.served |= {
        f"{BASE}/sealed/{PRODUCT["id"]}":       PRODUCT,
        f"{BASE}/sealed":                       products,
        f"{BASE}/expansions/{SET_ID}/sealed":   products[:2],
        f"{BASE}/ja/cards":                     cards(3),
        f"{BASE}/ja/expansions":                [EXPANSION],
        f"{BASE}/ja/expansions/{SET_ID}/cards": cards(2),
    }
    settings = {"db_path": tmp_path / "test.db"}
    client   = api.client(PokemonClient, storage=settings)
    yield client
    await client.close()


async def read(walk: AsyncIterator[Any]) -> int:
    """Read a walk to its end, and return how many records it gave."""
    return len([record async for record in walk])


# Each kind of sync: how to run it, how to read the same thing, how many
# records that is, and how many pages.
SYNCS = {
    "card": (
        lambda c, **age: c.sync_cards(card_id=CARD_ID, **age),
        lambda c: c.get_card(CARD_ID), 1, 1,
    ),
    "expansion's cards": (
        lambda c, **age: c.sync_cards(expansion_id=SET_ID, **age),
        lambda c: c.get_expansion_cards(SET_ID), 250, 3,
    ),
    "cards": (
        lambda c, **age: c.sync_cards(**age),
        lambda c: read(c.get_all_cards()), 250, 3,
    ),
    "expansion": (
        lambda c, **age: c.sync_expansions(expansion_id=SET_ID, **age),
        lambda c: c.get_expansion(SET_ID), 1, 1,
    ),
    "expansions": (
        lambda c, **age: c.sync_expansions(**age),
        lambda c: read(c.get_all_expansions()), 101, 2,
    ),
    "product": (
        lambda c, **age: c.sync_products(product_id=PRODUCT["id"], **age),
        lambda c: c.get_product(PRODUCT["id"]), 1, 1,
    ),
    "expansion's products": (
        lambda c, **age: c.sync_products(expansion_id=SET_ID, **age),
        lambda c: c.get_expansion_products(SET_ID), 2, 1,
    ),
    "products": (
        lambda c, **age: c.sync_products(**age),
        lambda c: read(c.get_all_products()), 101, 2,
    ),
}


@pytest.mark.parametrize("name", SYNCS)
async def test_a_sync_buys_again_and_a_read_does_not(
    client: PokemonClient, api: FakeAPI, name: str,
):
    sync, get, records, pages = SYNCS[name]

    # Nothing is held, so an age cannot spare it.
    assert await sync(client, max_age=DAY) == records
    assert len(api.requests) == pages
    await get(client)
    assert await sync(client, max_age=DAY) == 0
    assert len(api.requests) == pages

    assert await sync(client, max_age=NOTHING) == records
    assert await sync(client) == records
    assert len(api.requests) == pages * 3


@pytest.mark.parametrize("name", SYNCS)
async def test_a_sync_needs_a_database(api: FakeAPI, name: str):
    client = api.client(PokemonClient)
    with pytest.raises(StorageRequiredError, match="sync_"):
        await SYNCS[name][0](client)
    assert api.requests == []
    await client.close()


@pytest.mark.parametrize("name", SYNCS)
async def test_a_sync_needs_the_api(client: PokemonClient, name: str):
    client._runtime.api.offline = True
    with pytest.raises(LocalOnlyError):
        await SYNCS[name][0](client)


async def test_a_read_after_a_sync_gives_what_it_bought(
    client: PokemonClient, api: FakeAPI,
):
    await client.get_card(CARD_ID)
    api.served[f"{BASE}/cards/{CARD_ID}"] = {**CARD, "name": "Renamed"}
    await client.sync_cards(card_id=CARD_ID)
    assert (await client.get_card(CARD_ID)).name == "Renamed"
    assert len(api.requests) == 2


async def test_one_record_and_one_expansion_are_two_syncs(
    client: PokemonClient, api: FakeAPI,
):
    for sync, id in (
        (client.sync_cards, {"card_id": "a"}),
        (client.sync_products, {"product_id": "a"}),
    ):
        with pytest.raises(ValueError, match="not both: .*_id='a' and"):
            await sync(expansion_id=SET_ID, **id)
    assert api.requests == []


async def test_the_plan_is_checked_before_a_sync(
    client: PokemonClient, api: FakeAPI,
):
    client._runtime.access.plan = Plan.STARTER
    for scope in ({}, {"card_id": CARD_ID}, {"expansion_id": SET_ID}):
        with pytest.raises(PlanAccessError):
            await client.sync_cards(graded_prices=True, **scope)
    assert api.requests == []


async def test_a_record_the_models_reject_does_not_end_a_sync(
    client: PokemonClient, api: FakeAPI,
):
    held = cards(150)
    held[3] = {**held[3], "name": None}
    # This one cannot even be a row.
    held[5] = {"id": "broken"}
    api.served[f"{BASE}/cards"] = held
    assert await client.sync_cards() == 149
    assert api.pages == [1, 2]
    assert (await client.get_card("card-0149")).id == "card-0149"


async def test_a_sync_stopped_part_way_does_not_count_as_whole(
    client: PokemonClient, api: FakeAPI,
):
    answers = api.transport.fallback

    def fail_on_page_2(request: Any) -> Any:
        if dict(request.params).get("page") == "2":
            return api._answer(request, 500, {"error": "down"})
        return answers(request)

    api.transport.fallback = fail_on_page_2
    with pytest.raises(Exception, match="500"):
        await client.sync_cards()
    api.transport.fallback = answers
    assert await client.storage.coverage() == []
    assert await client.sync_cards(max_age=DAY) == 250


# ── The catalogue ────────────────────────────────────────────────────────────

async def test_a_catalogue_is_expansions_then_cards_then_products(
    client: PokemonClient, api: FakeAPI,
):
    result = await client.sync_catalog()
    assert result == SyncResult(cards=250, expansions=101, products=101)
    assert api.paths == (
        [f"{BASE}/expansions"] * 2
        + [f"{BASE}/cards"] * 3
        + [f"{BASE}/sealed"] * 2
    )
    assert await client.sync_catalog(max_age=DAY) == (0, 0, 0)
    assert len(api.requests) == 7


async def test_a_catalogue_can_be_one_expansion(
    client: PokemonClient, api: FakeAPI,
):
    assert await client.sync_catalog(expansion_id=SET_ID) == (250, 1, 2)

    api.requests.clear()
    with pytest.raises(NotFoundError):
        await client.sync_catalog(expansion_id="nope")
    assert api.paths == [f"{BASE}/expansions/nope"]


# ── Languages ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("language", [
    Language.JAPANESE, LanguageCode.JAPANESE, mtg.Language.JAPANESE, "ja", "JA",
])
async def test_a_language_is_a_collection_of_its_own(
    client: PokemonClient, api: FakeAPI, language: Any,
):
    assert await client.sync_catalog(language=language) == (3, 1, 101)
    assert set(api.paths) == {
        f"{BASE}/ja/expansions", f"{BASE}/ja/cards", f"{BASE}/sealed",
    }
    assert await client.sync_cards(language=language, max_age=DAY) == 0
    assert await client.sync_cards(max_age=DAY) == 250


async def test_one_expansion_in_a_language(
    client: PokemonClient, api: FakeAPI,
):
    assert await client.sync_cards(expansion_id=SET_ID, language="ja") == 2
    assert api.paths == [f"{BASE}/ja/expansions/{SET_ID}/cards"]


async def test_a_language_the_api_lacks_is_refused_unsent(
    client: PokemonClient, api: FakeAPI,
):
    for call in (client.sync_catalog, client.sync_cards):
        with pytest.raises(UnsupportedLanguageError) as caught:
            await call(language=mtg.Language.FRENCH)
        assert caught.value.language == "French"
        assert caught.value.supported == ("English", "Japanese")
    assert api.requests == []


# ── Sealed products ──────────────────────────────────────────────────────────

async def test_products_are_read_like_cards(
    client: PokemonClient, api: FakeAPI,
):
    for _ in range(2):
        product = await client.get_product(PRODUCT["id"])
        assert product.id == PRODUCT["id"]
    assert len(api.requests) == 1

    # One held product is not its expansion, nor an expansion the game.
    for get, pages in (
        (lambda: client.get_expansion_products(SET_ID), 1),
        (lambda: read(client.get_all_products()), 2),
    ):
        api.requests.clear()
        await get()
        assert len(api.requests) == pages
        await get()
        assert len(api.requests) == pages
    # The expansion came with it.
    assert (await client.get_expansion(PRODUCT["expansion"]["id"])).name
    assert len(api.requests) == pages


async def test_a_product_search_always_asks_the_api(
    client: PokemonClient, api: FakeAPI,
):
    await client.sync_products()
    before = await client.storage.coverage()
    api.requests.clear()

    results = client.search_products(id="p1")
    assert str(results.source) == "api"
    await results.to_list()
    assert len(api.requests) == 2
    assert await client.storage.coverage() == before

    results = client.search_products(id="p100", local=True)
    assert [product.id for product in await results.to_list()] == ["p100"]
    assert not results.complete
    assert len(api.requests) == 2


async def test_a_sync_of_a_record_that_cannot_be_kept_says_so(
    client: PokemonClient, api: FakeAPI,
):
    # 0 would say that `max_age` spared it, and that nothing was bought.
    api.served[f"{BASE}/cards/{CARD_ID}"] = {
        **CARD, "expansion_sort_order": None,
    }
    with pytest.raises(ModelValidationError):
        await client.sync_cards(card_id=CARD_ID)
    assert len(api.requests) == 1


@pytest.mark.parametrize("change", [
    {"expansion_sort_order": None}, {"id": None}, {"id": 7},
])
async def test_an_unusable_record_does_not_make_every_sync_buy(
    client: PokemonClient, api: FakeAPI, change: dict[str, Any],
):
    served       = cards(150)
    served[120] |= change
    api.served[f"{BASE}/cards"] = served
    assert await client.sync_cards(max_age=DAY) == 149
    api.requests.clear()
    assert await client.sync_cards(max_age=DAY) == 0
    assert api.requests == []
    # It was read, and is still not held whole.
    assert await client.storage.coverage() == []
    assert await client.sync_cards(max_age=NOTHING) == 149

    # One more row does not stand for the record that is missing.
    api.served[f"{BASE}/cards/other"] = {**CARD, "id": "other"}
    await client.get_card("other")
    with pytest.raises(ModelValidationError):
        await read(client.get_all_cards())


async def test_a_record_missed_by_a_walk_is_not_taken_for_unusable(
    client: PokemonClient, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    held = api.served[f"{BASE}/cards"]
    send = api.transport.send

    async def growing(request: Any) -> Any:
        answer = await send(request)
        if len(held) == 250:
            held.insert(0, cards(1, 900)[0])
        return answer

    monkeypatch.setattr(api.transport, "send", growing)
    # The new card is on a page already read, and another is on two.
    assert await client.sync_cards(max_age=DAY) == 250
    assert await client.sync_cards(max_age=DAY) == 251


async def test_clearing_forgets_when_a_collection_was_read(
    client: PokemonClient, api: FakeAPI,
):
    api.served[f"{BASE}/cards"][0] |= {"expansion_sort_order": None}
    await client.sync_cards()
    await client.storage.clear()
    assert await client.sync_cards(max_age=DAY) == 249


async def test_max_age_counts_age_alone(client: PokemonClient, api: FakeAPI):
    await client.sync_cards(expansion_id=SET_ID)
    await client.dispatch(parse_event(delivery(RAW_PRICES, SET_ID)))
    api.requests.clear()
    spared = {"expansion_id": SET_ID, "raw_prices": True}
    assert await client.sync_cards(**spared, max_age=DAY) == 0
    assert api.requests == []
    # A read that asks for prices still does not take the old ones.
    await client.get_expansion_cards(SET_ID, raw_prices=True)
    assert api.requests != []
