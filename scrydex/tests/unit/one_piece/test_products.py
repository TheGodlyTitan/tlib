"""One Piece's sealed products, offline: URL, routing and write-back.

The payload in ``payloads/one_piece/`` is the Pokemon sealed shape over a
recorded One Piece expansion -- no One Piece sealed response has been
captured, so the model is written against the shape the API serves for the
one game it has been seen on. Nothing here reaches the network or needs
a key.
"""
from __future__ import annotations
from datetime import timedelta
import asyncio

import pytest

from scrydex.one_piece import OnePieceNamespace
from scrydex.storage import ScrydexStorage

from support.payloads import payload

from support.fakes import FakeHTTP, fake_client


PRODUCT = payload("one_piece/product")

EXPANSION_ID = PRODUCT["expansion"]["id"]

PRODUCT_PATH            = f"/onepiece/v1/sealed/{PRODUCT["id"]}"
EXPANSION_PRODUCTS_PATH = f"/onepiece/v1/expansions/{EXPANSION_ID}/sealed"
ALL_PRODUCTS_PATH       = "/onepiece/v1/sealed"

# 101 products is the smallest set that needs a second page.
EXPANSION_PRODUCTS = [
    {**PRODUCT, "id": f"{EXPANSION_ID}-s{n}"} for n in range(1, 102)
]
# The expansion's products plus one from a second expansion, so a sweep of
# the set cannot pass for the catalogue.
ALL_PRODUCTS = [
    *EXPANSION_PRODUCTS,
    {
        **PRODUCT,
        "id": "OP99-s1",
        "expansion": {**PRODUCT["expansion"], "id": "OP99"},
    },
]


@pytest.fixture
def namespace(db_path):
    storage = ScrydexStorage(db_path)
    http = FakeHTTP(
        bodies      = {PRODUCT_PATH: PRODUCT},
        collections = {
            EXPANSION_PRODUCTS_PATH: EXPANSION_PRODUCTS,
            ALL_PRODUCTS_PATH:       ALL_PRODUCTS,
        },
    )
    # The real default TTL, in seconds.
    yield OnePieceNamespace(fake_client(storage, http, ttl=86400.0))
    asyncio.run(storage.close())


async def _walk(products) -> list[str]:
    return [product.id async for product in products]


def test_the_resource_owns_the_sealed_path(namespace):
    assert namespace._products.PATH == "sealed"
    assert namespace._products._url(PRODUCT["id"]) == PRODUCT_PATH
    assert namespace._products.expansion_url(EXPANSION_ID) == (
        EXPANSION_PRODUCTS_PATH
    )


async def test_product_is_served_from_storage_on_the_second_get(namespace):
    http    = namespace._client._http
    fetched = await namespace.get_product(PRODUCT["id"])
    assert fetched.name == PRODUCT["name"]
    # Equality covers the whole round trip: images, variants, prices, trends.
    assert (await namespace.get_product(PRODUCT["id"])) == fetched
    assert http.paths == [PRODUCT_PATH]


async def test_a_product_stores_the_expansion_it_carries(namespace):
    await namespace.get_product(PRODUCT["id"])
    held = await namespace._expansions._repository.get_expansion(EXPANSION_ID)
    assert held is not None and held.id == EXPANSION_ID


async def test_a_sync_buys_the_product_again(namespace):
    http = namespace._client._http
    await namespace.get_product(PRODUCT["id"])
    assert (await namespace.sync_products(product_id=PRODUCT["id"])) == 1
    assert http.paths == [PRODUCT_PATH, PRODUCT_PATH]


async def test_expansion_products_are_paged_then_served_from_storage(namespace):
    http    = namespace._client._http
    fetched = await namespace.get_expansion_products(EXPANSION_ID)
    # 101 products at 100 a page is two requests, so two credits.
    assert len(fetched) == len(EXPANSION_PRODUCTS)
    assert http.paths == [EXPANSION_PRODUCTS_PATH] * 2

    again = await namespace.get_expansion_products(EXPANSION_ID)
    assert [p.id for p in again] == sorted(p.id for p in fetched)
    assert len(http.paths) == 2


async def test_a_single_product_does_not_pass_for_its_expansion(namespace):
    """One product is local, but no sweep has said what the expansion holds."""
    await namespace.get_product(PRODUCT["id"])
    assert len(await namespace.get_expansion_products(EXPANSION_ID)) == (
        len(EXPANSION_PRODUCTS)
    )


async def test_all_products_are_paged_then_served_from_storage(namespace):
    http    = namespace._client._http
    fetched = await _walk(namespace.get_all_products())
    assert fetched == [product["id"] for product in ALL_PRODUCTS]
    # 102 products at 100 a page is two requests, so two credits.
    assert http.paths == [ALL_PRODUCTS_PATH] * 2

    assert (await _walk(namespace.get_all_products())) == sorted(fetched)
    assert len(http.paths) == 2


async def test_an_expansions_coverage_does_not_pass_for_the_catalogue(namespace):
    """101 of the 102 products are local, under the expansion's own row."""
    http = namespace._client._http
    await namespace.get_expansion_products(EXPANSION_ID)
    assert len(await _walk(namespace.get_all_products())) == len(ALL_PRODUCTS)
    assert len(http.paths) == 4


async def test_a_sync_walks_the_catalogue_again(namespace):
    http = namespace._client._http
    await _walk(namespace.get_all_products())
    assert (await namespace.sync_products()) == len(ALL_PRODUCTS)
    assert len(http.paths) == 4


# Syncing products


async def test_a_product_and_an_expansion_cannot_be_synced_together(namespace):
    http = namespace._client._http
    with pytest.raises(ValueError, match="not both"):
        await namespace.sync_products(
            product_id=PRODUCT["id"], expansion_id=EXPANSION_ID,
        )
    assert http.paths == []


async def test_a_sync_walks_one_expansion(namespace):
    http = namespace._client._http
    assert (await namespace.sync_products(expansion_id=EXPANSION_ID)) == len(
        EXPANSION_PRODUCTS,
    )
    # 101 products at 100 a page is two credits, and nothing stored
    # answered for either page.
    assert http.paths == [EXPANSION_PRODUCTS_PATH] * 2


async def test_max_age_skips_a_product_younger_than_it(namespace):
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
    assert len(http.paths) == bought + 1


async def test_max_age_skips_a_set_swept_more_recently(namespace):
    http = namespace._client._http
    await namespace.get_expansion_products(EXPANSION_ID)
    bought = len(http.paths)

    assert (await namespace.sync_products(
        expansion_id=EXPANSION_ID, max_age=timedelta(days=1),
    )) == 0
    assert len(http.paths) == bought


async def test_max_age_always_buys_a_product_that_is_not_stored(namespace):
    assert (await namespace.sync_products(
        product_id=PRODUCT["id"], max_age=timedelta(days=1),
    )) == 1


# Searching products


def test_a_search_limit_below_one_is_refused(namespace):
    # Documented on `search_products`, and refused in the `def` rather
    # than at the first page: a limit of 0 would buy a page and yield
    # nothing out of it.
    with pytest.raises(ValueError, match="at least 1"):
        namespace.search_products(name="Luffy", limit=0)
