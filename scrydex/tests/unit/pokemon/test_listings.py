"""Pokemon listing snapshots, offline: discovering them, and refreshing them.

A snapshot is Pokemon's alone -- no other game has listings -- so it
is asserted here rather than in core/. What is worth asserting is what a
snapshot costs: a stored one is read for no credit, each sort order is
its own snapshot, a discover replaces the whole of one, and a refresh
takes the stalest first and stops at its cap.

The payloads in ``payloads/`` are real recorded responses, trimmed of their
``{"data": ...}`` envelope. Nothing here reaches the network or needs a key.
"""
from __future__ import annotations
from datetime import datetime, timedelta, UTC
import asyncio

import pytest

from scrydex.api import request_key
from scrydex.core.cards import CardsResource

from scrydex.pokemon import ListingSort, PokemonNamespace
from scrydex.storage import ScrydexStorage

from support.fakes import FakeHTTP, fake_client
from support.payloads import payload


CARD      = payload("card")
EXPANSION = payload("expansion")
LISTING   = payload("listing")
PRODUCT   = payload("product")


BODIES = {
    f"/pokemon/v1/cards/{CARD["id"]}":           CARD,
    f"/pokemon/v1/expansions/{EXPANSION["id"]}": EXPANSION,
    f"/pokemon/v1/sealed/{PRODUCT["id"]}":       PRODUCT,
}


# 101 cards is the smallest set that needs a second page.
EXPANSION_ID         = CARD["expansion"]["id"]
EXPANSION_CARDS_PATH = f"/pokemon/v1/expansions/{EXPANSION_ID}/cards"
EXPANSION_CARDS = [
    {**CARD, "id": f"{EXPANSION_ID}-{n}"} for n in range(1, 102)
]
ALL_CARDS_PATH = "/pokemon/v1/cards"
# The card's own expansion, served on its own path too: a scoped sync
# buys the expansion before it walks the cards.
BODIES[f"/pokemon/v1/expansions/{EXPANSION_ID}"] = CARD["expansion"]


def page_key(path: str, page: int = 1) -> str:
    return request_key(
        path, {"page": page, "page_size": 100, "include": CardsResource.INCLUDE},
    )
# 101 listings is the smallest collection that needs a second page.
CARD_LISTINGS_PATH = f"/pokemon/v1/cards/{CARD["id"]}/listings"
CARD_LISTINGS = [
    {**LISTING, "id": f"6d690f4c-e467-432a-9735-{n:012d}", "card_id": CARD["id"]}
    for n in range(1, 102)
]
# A second card with listings of its own, so a card-scoped refresh has
# something it must leave alone.
CARD_B_ID            = "me2-999"
CARD_B_LISTINGS_PATH = f"/pokemon/v1/cards/{CARD_B_ID}/listings"
CARD_B_LISTINGS = [
    {**LISTING, "id": f"7ae1b0c2-1111-4222-8333-{n:012d}", "card_id": CARD_B_ID}
    for n in range(1, 11)
]
# 101 expansions is the smallest collection that needs a second page.
ALL_EXPANSIONS_PATH = "/pokemon/v1/expansions"
EXPANSIONS          = [{**EXPANSION, "id": f"me{n}"} for n in range(1, 102)]
EXPANSION_IDS       = [expansion["id"] for expansion in EXPANSIONS]
# 101 products is the smallest set that needs a second page.
PRODUCT_EXPANSION_ID    = PRODUCT["expansion"]["id"]
EXPANSION_PRODUCTS_PATH = f"/pokemon/v1/expansions/{PRODUCT_EXPANSION_ID}/sealed"
EXPANSION_PRODUCTS = [
    {**PRODUCT, "id": f"{PRODUCT_EXPANSION_ID}-s{n}"} for n in range(1, 102)
]
# Every product of the namespace: the one expansion's, plus one more from a
# second expansion, so a sweep of the set cannot pass for the catalogue.
ALL_PRODUCTS_PATH = "/pokemon/v1/sealed"
ALL_PRODUCTS = [
    *EXPANSION_PRODUCTS,
    {
        **PRODUCT,
        "id": "zz1-s1",
        "expansion": {**PRODUCT["expansion"], "id": "zz1"},
    },
]
# The fixture catalogue is one expansion, so both collections hold the same
# cards; what differs is the path, and so the coverage scope.
COLLECTIONS = {
    EXPANSION_CARDS_PATH: EXPANSION_CARDS,
    ALL_CARDS_PATH:       EXPANSION_CARDS,
    ALL_EXPANSIONS_PATH:  EXPANSIONS,
    CARD_LISTINGS_PATH:   CARD_LISTINGS,
    CARD_B_LISTINGS_PATH: CARD_B_LISTINGS,
    EXPANSION_PRODUCTS_PATH: EXPANSION_PRODUCTS,
    ALL_PRODUCTS_PATH:       ALL_PRODUCTS,
    # The card fixtures' expansion sells no sealed products, which a
    # scoped `sync_catalog` has to be able to find out rather than
    # trip over.
    f"/pokemon/v1/expansions/{EXPANSION_ID}/sealed": [],
    # The language paths, which serve the same two collections under a
    # segment of their own -- so what a language sync proves is the
    # path it asked for and the coverage scope it wrote, not the
    # records, which are the fixture's either way.
    "/pokemon/v1/en/cards":      EXPANSION_CARDS,
    "/pokemon/v1/en/expansions": EXPANSIONS,
    "/pokemon/v1/ja/cards":      EXPANSION_CARDS,
    "/pokemon/v1/ja/expansions": EXPANSIONS,
}


def _http() -> FakeHTTP:
    """The shared fake, over this file's bodies and collections."""
    return FakeHTTP(BODIES, COLLECTIONS)


@pytest.fixture
def namespace(db_path):
    storage = ScrydexStorage(db_path)
    # The real default TTL, in seconds.
    yield PokemonNamespace(fake_client(storage, _http(), ttl=86400.0))
    asyncio.run(storage.close())


# Listing snapshots


def _snapshot_key(path: str, sort: ListingSort, page: int, size: int) -> str:
    """The request key `_request` stores a snapshot's page under."""
    return request_key(
        path, {"orderBy": sort.order_by, "page": page, "page_size": size},
    )


async def _age_snapshot(namespace, card_id, sort, age: timedelta) -> None:
    """Backdate one stored snapshot, so `max_age` has something to skip."""
    storage = namespace._client._storage
    async with storage.transaction():
        await storage.execute(
            "UPDATE scrydex_pokemon_listings SET updated_at = ? "
            "WHERE card_id = ? AND sort = ?",
            ((datetime.now(UTC) - age).isoformat(), card_id, sort.value),
        )


async def test_a_snapshot_is_none_before_it_is_discovered(namespace):
    # `None` means no snapshot, which is a different thing from a stale
    # one -- and it is why this read never falls through to the API.
    assert (await namespace.get_listings(CARD["id"])) is None
    assert namespace._client._http.paths == []


async def test_discover_stores_a_snapshot_and_returns_nothing(namespace):
    assert (await namespace.discover_listings(card_id=CARD["id"], n=10)) is None

    snapshot = await namespace.get_listings(CARD["id"])
    assert snapshot is not None
    assert snapshot.card_id == CARD["id"]
    assert snapshot.sort is ListingSort.NEWEST
    assert [str(listing.id) for listing in snapshot.data] == [
        listing["id"] for listing in CARD_LISTINGS[:10]
    ]


async def test_a_stored_snapshot_is_read_for_no_credit(namespace):
    http = namespace._client._http
    await namespace.discover_listings(card_id=CARD["id"], n=10)
    bought = len(http.paths)

    for _ in range(3):
        assert (await namespace.get_listings(CARD["id"])) is not None
    assert len(http.paths) == bought


async def test_discover_asks_the_api_for_the_sort_order(namespace):
    storage = namespace._client._storage
    await namespace.discover_listings(
        card_id=CARD["id"], sort=ListingSort.CHEAPEST, n=10,
    )
    # The `orderBy` is part of the request key, so a stored body under
    # that key is proof the parameter was sent and not merely recorded.
    assert await storage.responses.get(
        _snapshot_key(CARD_LISTINGS_PATH, ListingSort.CHEAPEST, 1, 10),
    )


async def test_the_query_is_stored_with_the_snapshot(namespace):
    await namespace.discover_listings(
        card_id=CARD["id"], sort=ListingSort.PRICIEST, n=150,
    )
    snapshot = await namespace.get_listings(CARD["id"], ListingSort.PRICIEST)
    # Sort and size both, because a refresh replays this rather than
    # being told it again.
    assert snapshot.params == {
        "orderBy": "-price", "page_size": 100, "n": 150,
    }


async def test_each_sort_order_is_its_own_snapshot(namespace):
    await namespace.discover_listings(
        card_id=CARD["id"], sort=ListingSort.NEWEST, n=10,
    )
    await namespace.discover_listings(
        card_id=CARD["id"], sort=ListingSort.CHEAPEST, n=5,
    )
    newest   = await namespace.get_listings(CARD["id"], ListingSort.NEWEST)
    cheapest = await namespace.get_listings(CARD["id"], ListingSort.CHEAPEST)
    # Two rows, not two views of one: the sort is half the key.
    assert len(newest.data) == 10
    assert len(cheapest.data) == 5
    assert (await namespace.get_listings(CARD["id"], ListingSort.OLDEST)) is None


async def test_discover_replaces_the_whole_snapshot(namespace, monkeypatch):
    await namespace.discover_listings(card_id=CARD["id"], n=10)
    first = await namespace.get_listings(CARD["id"])

    # What a few hours of selling looks like from here: three listings
    # under that card where there were a hundred and one, none of them
    # the same. The shared fake copies the collections it was handed, so
    # the replacement goes into the transport's own dict rather than this
    # module's.
    collections = namespace._client._http.collections
    monkeypatch.setitem(collections, CARD_LISTINGS_PATH, [
        {**LISTING, "id": f"aaaaaaaa-0000-4000-8000-{n:012d}",
         "card_id": CARD["id"]}
        for n in range(1, 4)
    ])
    await namespace.discover_listings(card_id=CARD["id"], n=10)
    second = await namespace.get_listings(CARD["id"])

    # Three listings where there were ten, and none of the old ones
    # survived: a snapshot is never merged into.
    assert len(second.data) == 3
    assert not (
        {row.id for row in second.data} & {row.id for row in first.data}
    )
    assert second.updated_at >= first.updated_at


async def test_a_snapshot_holds_exactly_n_from_whole_pages(namespace):
    http = namespace._client._http
    await namespace.discover_listings(card_id=CARD["id"], n=101)
    snapshot = await namespace.get_listings(CARD["id"])
    # 101 at 100 a page is two credits, and the snapshot holds 101 of
    # the 200 the second page could have carried.
    assert http.paths == [CARD_LISTINGS_PATH] * 2
    assert len(snapshot.data) == 101


async def test_an_n_past_the_end_stores_what_there_is(namespace):
    await namespace.discover_listings(card_id=CARD["id"], n=10_000)
    snapshot = await namespace.get_listings(CARD["id"])
    # The walk stops on `total_count`, not on `n`.
    assert len(snapshot.data) == len(CARD_LISTINGS)


@pytest.mark.parametrize("n", [0, -1])
async def test_an_n_below_one_is_refused_before_it_costs_a_credit(namespace, n):
    with pytest.raises(ValueError, match="n must be at least 1"):
        await namespace.discover_listings(card_id=CARD["id"], n=n)
    assert namespace._client._http.paths == []


async def test_discover_never_replays_a_stored_body(namespace):
    http = namespace._client._http
    await namespace.discover_listings(card_id=CARD["id"], n=10)
    # Inside the endpoint TTL, and bought again regardless: a snapshot
    # of an hour ago is not an answer to what is selling now.
    await namespace.discover_listings(card_id=CARD["id"], n=10)
    assert http.paths == [CARD_LISTINGS_PATH] * 2


# Refreshing snapshots


async def test_a_refresh_with_nothing_stored_buys_nothing(namespace):
    # Refreshing only replays snapshots that exist. A card nobody has
    # discovered is a card this call spends nothing on.
    assert (await namespace.refresh_listings()) == 0
    assert namespace._client._http.paths == []


async def test_a_refresh_replays_the_stored_query(namespace):
    http    = namespace._client._http
    storage = namespace._client._storage
    await namespace.discover_listings(
        card_id=CARD["id"], sort=ListingSort.CHEAPEST, n=5,
    )
    bought = len(http.paths)

    assert (await namespace.refresh_listings()) == 1
    assert len(http.paths) == bought + 1
    # The same sort and the same size, read back off the row.
    assert await storage.responses.get(
        _snapshot_key(CARD_LISTINGS_PATH, ListingSort.CHEAPEST, 1, 5),
    )
    snapshot = await namespace.get_listings(CARD["id"], ListingSort.CHEAPEST)
    assert len(snapshot.data) == 5
    assert snapshot.params["n"] == 5


async def test_a_refresh_is_capped_by_max_snapshots(namespace):
    for sort in ListingSort:
        await namespace.discover_listings(card_id=CARD["id"], sort=sort, n=5)
    http   = namespace._client._http
    bought = len(http.paths)

    # Four snapshots stored, two replaced, two left stale -- and a
    # return equal to the cap is how a caller knows to call again.
    assert (await namespace.refresh_listings(max_snapshots=2)) == 2
    assert len(http.paths) == bought + 2
    assert (await namespace.refresh_listings(max_snapshots=2)) == 2
    assert (await namespace.refresh_listings(max_snapshots=2)) == 2


async def test_a_refresh_takes_the_stalest_snapshot_first(namespace):
    await namespace.discover_listings(
        card_id=CARD["id"], sort=ListingSort.NEWEST, n=5,
    )
    await namespace.discover_listings(
        card_id=CARD["id"], sort=ListingSort.OLDEST, n=5,
    )
    await _age_snapshot(
        namespace, CARD["id"], ListingSort.OLDEST, timedelta(days=7),
    )
    fresh = await namespace.get_listings(CARD["id"], ListingSort.NEWEST)

    assert (await namespace.refresh_listings(max_snapshots=1)) == 1
    # The week-old one was replaced and the minute-old one left alone.
    assert (
        await namespace.get_listings(CARD["id"], ListingSort.OLDEST)
    ).updated_at > fresh.updated_at
    assert (
        await namespace.get_listings(CARD["id"], ListingSort.NEWEST)
    ).updated_at == fresh.updated_at


async def test_max_age_skips_a_snapshot_younger_than_it(namespace):
    http = namespace._client._http
    await namespace.discover_listings(card_id=CARD["id"], n=5)
    bought = len(http.paths)

    assert (await namespace.refresh_listings(max_age=timedelta(days=1))) == 0
    assert len(http.paths) == bought
    # And one older than it is bought.
    await _age_snapshot(
        namespace, CARD["id"], ListingSort.NEWEST, timedelta(days=2),
    )
    assert (await namespace.refresh_listings(max_age=timedelta(days=1))) == 1
    assert len(http.paths) == bought + 1


async def test_a_refresh_can_be_narrowed_to_one_card(namespace):
    await namespace.discover_listings(card_id=CARD["id"], n=5)
    await namespace.discover_listings(card_id=CARD_B_ID, n=5)
    other  = await namespace.get_listings(CARD_B_ID)
    http   = namespace._client._http
    bought = len(http.paths)

    assert (await namespace.refresh_listings(card_id=CARD["id"])) == 1
    assert http.paths[bought:] == [CARD_LISTINGS_PATH]
    assert (
        await namespace.get_listings(CARD_B_ID)
    ).updated_at == other.updated_at


@pytest.mark.parametrize("cap", [0, -1])
async def test_a_max_snapshots_below_one_is_refused(namespace, cap):
    await namespace.discover_listings(card_id=CARD["id"], n=5)
    http   = namespace._client._http
    bought = len(http.paths)
    with pytest.raises(ValueError, match="max_snapshots must be at least 1"):
        await namespace.refresh_listings(max_snapshots=cap)
    assert len(http.paths) == bought
