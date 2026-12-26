"""Listing snapshots: buying, reading and buying again."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from datetime import UTC, datetime, timedelta
import asyncio

import pytest

from scrydex import (
    APIError,
    ConnectionFailedError,
    LocalOnlyError,
    NotFoundError,
    PokemonClient,
    RateLimitError,
    StorageRequiredError,
)
from scrydex.pokemon import ListingSort

from support.fake_api import FakeAPI
from support.payloads import payload

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path


LISTING = payload("listing")
ONE     = "/pokemon/v1/cards/one/listings"
TWO     = "/pokemon/v1/cards/two/listings"


def listings(count: int, group: int = 0) -> list[dict[str, Any]]:
    """Return distinct listings."""
    return [
        {**LISTING, "id": f"{group:08}-0000-4000-8000-{n:012}"}
        for n in range(count)
    ]


@pytest.fixture
def api() -> FakeAPI:
    return FakeAPI({ONE: listings(101), TWO: listings(10)})


@pytest.fixture
async def client(api: FakeAPI, tmp_path: Path) -> AsyncIterator[PokemonClient]:
    settings = {"db_path": tmp_path / "test.db"}
    client   = api.client(PokemonClient, storage=settings)
    yield client
    await client.close()


async def age(client: PokemonClient, card_id: str, days: int) -> None:
    """Make a card's snapshots older."""
    storage = client._runtime.storage
    then    = (datetime.now(UTC) - timedelta(days=days)).isoformat()
    async with storage.transaction():
        await storage.execute(
            "UPDATE scrydex_pokemon_listings SET updated_at = ?, tried_at = ? "
            "WHERE card_id = ?",
            (then, then, card_id),
        )


# ── Buying ───────────────────────────────────────────────────────────────────

async def test_a_snapshot_is_read_only_from_storage(
    client: PokemonClient, api: FakeAPI,
):
    assert await client.get_listings("one") is None
    assert api.requests == []
    await client.discover_listings("one", n=10)
    for _ in range(2):
        snapshot = await client.get_listings("one")
        assert snapshot is not None
        assert (snapshot.card_id, snapshot.sort) == ("one", "newest")
        assert [str(each.id) for each in snapshot.data] == [
            each["id"] for each in listings(10)
        ]
        assert snapshot.updated_at.tzinfo is not None
    assert api.requests == [
        (ONE, {"page": "1", "page_size": "10", "orderBy": "-sold_at"}),
    ]


@pytest.mark.parametrize("n, pages, kept", [
    (1, 1, 1), (100, 1, 100), (101, 2, 101), (150, 2, 101), (10_000, 2, 101),
])
async def test_pages_are_bought_whole_and_n_are_kept(
    client: PokemonClient, api: FakeAPI, n: int, pages: int, kept: int,
):
    await client.discover_listings("one", n=n)
    snapshot = await client.get_listings("one")
    assert snapshot is not None
    assert (len(api.requests), len(snapshot.data)) == (pages, kept)


async def test_each_order_is_a_snapshot_of_its_own(client: PokemonClient):
    await client.discover_listings("one", n=10)
    await client.discover_listings("one", ListingSort.CHEAPEST, n=5)
    for sort, held in (("newest", 10), ("cheapest", 5)):
        snapshot = await client.get_listings("one", sort)
        assert snapshot is not None and len(snapshot.data) == held
    assert await client.get_listings("one", ListingSort.OLDEST) is None


async def test_buying_again_replaces_the_whole_snapshot(
    client: PokemonClient, api: FakeAPI,
):
    await client.discover_listings("one", n=10)
    api.served[ONE] = listings(3, group=1)
    await client.discover_listings("one", n=10)
    snapshot = await client.get_listings("one")
    assert snapshot is not None
    assert [str(each.id) for each in snapshot.data] == [
        each["id"] for each in listings(3, group=1)
    ]
    api.served[ONE] = []
    await client.discover_listings("one", n=10)
    snapshot = await client.get_listings("one")
    assert snapshot is not None and snapshot.data == []


async def test_what_cannot_be_bought_leaves_the_snapshot(
    client: PokemonClient, api: FakeAPI,
):
    await client.discover_listings("one", n=5)
    del api.served[ONE]
    with pytest.raises(NotFoundError):
        await client.discover_listings("one", n=5)
    assert await client.get_listings("one") is not None

    api.requests.clear()
    for n in (0, -1):
        with pytest.raises(ValueError, match="n must be at least 1"):
            await client.discover_listings("one", n=n)
    client._runtime.api.offline = True
    with pytest.raises(LocalOnlyError):
        await client.discover_listings("one")
    assert api.requests == []


async def test_buying_needs_a_database(api: FakeAPI):
    client = api.client(PokemonClient)
    with pytest.raises(StorageRequiredError, match="discover_listings"):
        await client.discover_listings("one")
    with pytest.raises(StorageRequiredError, match="refresh_listings"):
        await client.refresh_listings()
    assert api.requests == []
    await client.close()


# ── Buying again ─────────────────────────────────────────────────────────────

async def test_a_refresh_repeats_each_snapshots_own_query(
    client: PokemonClient, api: FakeAPI,
):
    assert await client.refresh_listings() == 0
    await client.discover_listings("one", ListingSort.PRICIEST, n=150)
    bought, api.requests = api.requests, []
    assert await client.refresh_listings() == 1
    assert api.requests == bought
    snapshot = await client.get_listings("one", ListingSort.PRICIEST)
    assert snapshot is not None
    assert snapshot.params == {"orderBy": "-price", "page_size": 100, "n": 150}


async def test_a_refresh_takes_the_oldest_first_up_to_its_limit(
    client: PokemonClient, api: FakeAPI,
):
    for card_id in ("one", "two"):
        await client.discover_listings(card_id, n=5)
    await age(client, "two", days=7)
    api.requests.clear()
    assert await client.refresh_listings(max_snapshots=1) == 1
    assert await client.refresh_listings(max_snapshots=1) == 1
    assert api.paths == [TWO, ONE]
    with pytest.raises(ValueError, match="max_snapshots must be at least 1"):
        await client.refresh_listings(max_snapshots=0)


async def test_a_refresh_can_be_narrowed(client: PokemonClient, api: FakeAPI):
    for card_id in ("one", "two"):
        await client.discover_listings(card_id, n=5)
    await age(client, "one", days=2)
    api.requests.clear()
    assert await client.refresh_listings(max_age=timedelta(days=1)) == 1
    assert await client.refresh_listings(card_id="two") == 1
    assert await client.refresh_listings(max_age=timedelta.max) == 0
    assert api.paths == [ONE, TWO]


async def test_a_snapshot_that_cannot_be_replaced_stops_no_other(
    client: PokemonClient, api: FakeAPI, caplog: pytest.LogCaptureFixture,
):
    # SDK-23: the first of these ended every refresh.
    api.served[ONE] = [{**LISTING, "price": "not a price"}]
    for card_id in ("one", "two"):
        await client.discover_listings(card_id, n=5)
    api.served[ONE] = listings(3)
    assert await client.refresh_listings() == 2

    await age(client, "one", days=7)
    del api.served[ONE]
    held = await client.get_listings("one")
    # The one that has gone is not first in line a second time.
    assert await client.refresh_listings(max_snapshots=1) == 0
    assert "card one has gone" in caplog.text
    assert await client.refresh_listings(max_snapshots=1) == 1
    # It is kept as it was, and still says how old it is.
    assert await client.get_listings("one") == held


async def held(client: PokemonClient, card_id: str) -> int:
    """Return how many listings a card's snapshot holds."""
    snapshot = await client.get_listings(card_id)
    assert snapshot is not None
    return len(snapshot.data)


def before_answer(
    api: FakeAPI, patch: pytest.MonkeyPatch, path: str, act: Any,
) -> None:
    """Run `act` once, while the first request for a path is on its way."""
    send, done = api.transport.send, []

    async def sent(request: Any) -> Any:
        if path in request.url and not done:
            done.append(True)
            await act()
        return await send(request)

    patch.setattr(api.transport, "send", sent)


@pytest.mark.parametrize("during", [ONE, TWO])
async def test_a_refresh_leaves_a_snapshot_bought_meanwhile(
    client:      PokemonClient,
    api:         FakeAPI,
    monkeypatch: pytest.MonkeyPatch,
    during:      str,
):
    for card_id in ("one", "two"):
        await client.discover_listings(card_id, n=5)
    await age(client, "one", days=7)
    before_answer(
        api, monkeypatch, during,
        lambda: client.discover_listings("two", n=9),
    )
    assert await client.refresh_listings() == 1
    assert await held(client, "two") == 9


async def test_two_refreshes_at_once_buy_each_snapshot_once(
    client: PokemonClient, api: FakeAPI,
):
    for card_id in ("one", "two"):
        await client.discover_listings(card_id, n=5)
    api.requests.clear()
    counts = await asyncio.gather(*(client.refresh_listings() for _ in "ab"))
    assert sum(counts) == 2
    assert sorted(api.paths) == [ONE, TWO]


async def test_a_refresh_does_not_bring_back_what_was_cleared(
    client: PokemonClient, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    for card_id in ("one", "two"):
        await client.discover_listings(card_id, n=5)
    before_answer(api, monkeypatch, "listings", client.storage.clear)
    assert await client.refresh_listings() == 0
    for card_id in ("one", "two"):
        assert await client.get_listings(card_id) is None


@pytest.mark.parametrize("status, body", [
    (400, {"error": "bad request"}),
    (500, {"error": "broken"}),
    (200, {"data": {"id": "not a page"}}),
    (200, {}),
])
async def test_a_card_that_always_fails_does_not_stay_first_in_line(
    client: PokemonClient, api: FakeAPI, status: int, body: dict[str, Any],
):
    for card_id in ("one", "two"):
        await client.discover_listings(card_id, n=5)
    await age(client, "one", days=7)
    answers = api.transport.fallback
    api.transport.fallback = lambda request: (
        api._answer(request, status, body) if ONE in request.url
        else answers(request)
    )
    with pytest.raises(APIError):
        await client.refresh_listings(max_snapshots=1)
    assert await client.refresh_listings(max_snapshots=1) == 1


@pytest.mark.parametrize("status", [401, 403])
async def test_a_failure_of_the_account_is_not_held_against_a_card(
    client: PokemonClient, api: FakeAPI, status: int,
):
    await client.discover_listings("one", n=5)
    await age(client, "one", days=7)
    answers = api.transport.fallback
    api.transport.fallback = lambda request: api._answer(
        request, status, {"error": "refused"},
    )
    with pytest.raises(APIError):
        await client.refresh_listings(max_age=timedelta(days=1))
    api.transport.fallback = answers
    assert await client.refresh_listings(max_age=timedelta(days=1)) == 1


@pytest.mark.parametrize("failure", [
    RateLimitError("/", "slow down"), ConnectionFailedError("/", "refused"),
])
async def test_a_failure_of_the_service_is_not_held_against_a_card(
    client:      PokemonClient,
    monkeypatch: pytest.MonkeyPatch,
    failure:     Exception,
):
    await client.discover_listings("one", n=5)
    await age(client, "one", days=7)

    async def fail(*args: Any, **kwargs: Any) -> Any:
        raise failure

    with monkeypatch.context() as patch:
        patch.setattr(client._runtime.fetcher, "buy", fail)
        with pytest.raises(type(failure)):
            await client.refresh_listings(max_age=timedelta(days=1))
    assert await client.refresh_listings(max_age=timedelta(days=1)) == 1


async def test_a_listing_that_is_no_object_is_left_out(
    client: PokemonClient, api: FakeAPI, caplog: pytest.LogCaptureFixture,
):
    api.served[ONE] = [*listings(2), "text", None]
    await client.discover_listings("one", n=5)
    assert await held(client, "one") == 2
    assert "2 record(s)" in caplog.text
    # They count towards the total, so there is no page 2 to buy.
    assert api.pages == [1]


async def test_an_empty_page_ends_the_listings(
    client: PokemonClient, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    # The API goes on counting listings that it no longer serves.
    answer = api._answer
    monkeypatch.setattr(
        api, "_answer",
        lambda request, status, body: answer(
            request, status, body | {"total_count": 500},
        ),
    )
    await client.discover_listings("one", n=300)
    assert await held(client, "one") == 101
    assert api.pages == [1, 2, 3]


async def test_a_listing_repeated_on_a_later_page_is_kept_once(
    client: PokemonClient, api: FakeAPI,
):
    # A sale added after page 1 moves its last listing on to page 2.
    first, *rest     = listings(151)
    api.served[ONE]  = [*rest[:100], rest[99], *rest[100:]]
    await client.discover_listings("one", n=150)
    snapshot = await client.get_listings("one")
    assert snapshot is not None
    assert [str(each.id) for each in snapshot.data] == [
        each["id"] for each in rest
    ]
    assert len(api.requests) == 2


async def test_a_cancelled_purchase_still_keeps_the_snapshot(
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
    task = asyncio.create_task(client.discover_listings("one", n=5))
    await saving.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await held(client, "one") == 5


@pytest.mark.parametrize("n", [1.5, "3"])
async def test_a_number_that_is_not_whole_is_refused_before_buying(
    client: PokemonClient, api: FakeAPI, n: Any,
):
    with pytest.raises(TypeError):
        await client.discover_listings("one", n=n)
    with pytest.raises(TypeError):
        await anext(client.get_all_cards(limit=n))
    assert api.requests == []
