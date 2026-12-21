"""Pokemon sealed products, offline: an expansion's, and the namespace's.

Sealed products belong to two of the six games, so the paging and the
coverage scope are asserted here for Pokemon and in
one_piece/test_products.py for One Piece. What matters is the scope: a
single product does not pass for its expansion, and one swept expansion
does not pass for the catalogue.

The payloads in ``payloads/`` are real recorded responses, trimmed of their
``{"data": ...}`` envelope. Nothing here reaches the network or needs a key.
"""
from __future__ import annotations

from datetime import timedelta
import asyncio

import pytest

from scrydex.api import request_key
from scrydex.core.cards import CardsResource

from scrydex.pokemon import PokemonNamespace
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


async def _walk(records, stop: int | None = None) -> list[str]:
    """The IDs an async iterator yields, abandoned after `stop` of them."""
    held: list[str] = []
    async for record in records:
        held.append(record.id)
        if len(held) == stop:
            break
    return held


# Products of an expansion


async def test_expansion_products_are_paged_then_served_from_storage(namespace):
    http    = namespace._client._http
    storage = namespace._client._storage

    fetched = (await namespace.get_expansion_products(PRODUCT_EXPANSION_ID))
    assert len(fetched) == len(EXPANSION_PRODUCTS)
    # 101 products at 100 a page is two requests, so two credits.
    assert http.paths == [EXPANSION_PRODUCTS_PATH] * 2
    # Each page is keyed by its own parameters, so neither overwrote the other.
    assert await storage.responses.get(
        f"{EXPANSION_PRODUCTS_PATH}?page=1&page_size=100",
    )
    assert await storage.responses.get(
        f"{EXPANSION_PRODUCTS_PATH}?page=2&page_size=100",
    )

    again = (await namespace.get_expansion_products(PRODUCT_EXPANSION_ID))
    assert sorted(p.id for p in again) == sorted(p.id for p in fetched)
    assert len(http.paths) == 2  # the second call spent nothing


async def test_a_single_product_does_not_pass_for_its_expansion(namespace):
    """One product is local, but no sweep has said what the expansion holds."""
    http = namespace._client._http
    await namespace.get_product(PRODUCT["id"])
    assert (await namespace.get_expansion_products(PRODUCT_EXPANSION_ID))
    assert http.paths.count(EXPANSION_PRODUCTS_PATH) == 2


async def test_fetch_expansion_products_writes_every_record(namespace):
    storage  = namespace._client._storage
    products = (await
        namespace._products.fetch_by_expansion(PRODUCT_EXPANSION_ID)
    )
    held = await namespace._products._repository.get_expansion_products(
        PRODUCT_EXPANSION_ID,
    )
    # By id from storage, in the order the API paged them from the API.
    assert {p.id for p in held} == {p.id for p in products}
    assert await storage.coverage.is_complete(
        EXPANSION_PRODUCTS_PATH, len(products),
    )


# Every product of the namespace


async def test_all_products_are_paged_then_served_from_storage(namespace):
    http = namespace._client._http

    fetched = (await _walk(namespace.get_all_products()))
    assert fetched == [product["id"] for product in ALL_PRODUCTS]
    # 102 products at 100 a page is two requests, so two credits.
    assert http.paths == [ALL_PRODUCTS_PATH] * 2

    # By expansion then ID from storage, which is the same order here.
    assert (await _walk(namespace.get_all_products())) == sorted(fetched)
    assert len(http.paths) == 2  # the second walk spent nothing


async def test_a_swept_expansion_does_not_pass_for_the_whole_catalogue(namespace):
    """101 of the 102 products are local, under the expansion's own row."""
    http = namespace._client._http
    await namespace.get_expansion_products(PRODUCT_EXPANSION_ID)
    assert len((await _walk(namespace.get_all_products()))) == len(ALL_PRODUCTS)
    assert http.paths.count(ALL_PRODUCTS_PATH) == 2


async def test_syncing_the_catalogue_pays_for_the_pages_again(namespace):
    http = namespace._client._http
    await _walk(namespace.get_all_products())
    assert (await namespace.sync_products()) == len(ALL_PRODUCTS)
    assert http.paths == [ALL_PRODUCTS_PATH] * 4


# Syncing a scope, and max_age


async def test_sync_products_and_an_expansion_are_exclusive(namespace):
    with pytest.raises(ValueError, match="not both"):
        await namespace.sync_products(
            product_id=PRODUCT["id"], expansion_id=PRODUCT_EXPANSION_ID,
        )
    assert namespace._client._http.paths == []


async def test_max_age_skips_a_product_synced_more_recently(namespace):
    http = namespace._client._http
    await namespace.get_product(PRODUCT["id"])
    bought = len(http.paths)

    assert (await namespace.sync_products(
        product_id=PRODUCT["id"], max_age=timedelta(days=1),
    )) == 0
    assert len(http.paths) == bought
    # Nothing stored is younger than no time at all.
    assert (await namespace.sync_products(
        product_id=PRODUCT["id"], max_age=timedelta(0),
    )) == 1


async def test_max_age_skips_a_product_set_swept_more_recently(namespace):
    http = namespace._client._http
    await namespace.get_expansion_products(PRODUCT_EXPANSION_ID)
    bought = len(http.paths)

    assert (await namespace.sync_products(
        expansion_id=PRODUCT_EXPANSION_ID, max_age=timedelta(days=1),
    )) == 0
    assert len(http.paths) == bought
    # And one swept longer ago is walked again.
    assert (await namespace.sync_products(
        expansion_id=PRODUCT_EXPANSION_ID, max_age=timedelta(0),
    )) == len(EXPANSION_PRODUCTS)
