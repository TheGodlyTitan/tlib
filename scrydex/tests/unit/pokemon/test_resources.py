"""Every Pokemon card and expansion resource, offline: URL, storage
routing, and write-back.

What the shared resources do for all six games is asserted once in
core/; what is here is Pokemon's own wiring of them -- the facade over
four resources, the body stored before any model sees it, and the two
TTLs that decide whether a stored row or a stored body is served again.

The payloads in ``payloads/`` are real recorded responses, trimmed of their
``{"data": ...}`` envelope. Nothing here reaches the network or needs a key.
Listings are in test_listings.py, sealed products in test_products.py, and
the language paths in test_languages.py.
"""
from __future__ import annotations
from datetime import datetime, timedelta, UTC
import asyncio
import json

import pytest

from scrydex.errors import PlanAccessError, ModelValidationError, NotFoundError
from scrydex.api import ScrydexResponse, request_key
from scrydex.core.cards import CardsResource
from scrydex.account import Plan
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


# Every card request carries `include`, so every card body is keyed
# with it -- see `scrydex.core.cards.INCLUDE`.
CARD_PATH = f"/pokemon/v1/cards/{CARD["id"]}"
CARD_KEY  = request_key(CARD_PATH, {"include": CardsResource.INCLUDE})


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


@pytest.mark.parametrize(
    ("attr", "resource_path", "record_id"),
    [
        ("_cards",      "cards",      CARD["id"]),
        ("_expansions", "expansions", EXPANSION["id"]),
        ("_listings",   "listings",   LISTING["id"]),
        ("_products",   "sealed",     PRODUCT["id"]),
    ],
)
def test_each_resource_owns_its_own_path(namespace, attr, resource_path, record_id):
    resource = getattr(namespace, attr)
    assert resource.PATH == resource_path
    assert resource._url(record_id) == f"/pokemon/v1/{resource_path}/{record_id}"


async def test_card_is_served_from_storage_on_the_second_get(namespace):
    http = namespace._client._http
    assert (await namespace.get_card(CARD["id"])).id == CARD["id"]
    await namespace.get_card(CARD["id"])
    assert http.paths == [f"/pokemon/v1/cards/{CARD["id"]}"]


async def test_the_facade_hands_the_include_requirements_down(db_path):
    # Starter reaches neither population reports nor graded prices, so
    # asking the facade for one and being refused -- before anything is
    # sent -- is what proves the flag reached the resource.
    storage = ScrydexStorage(db_path)
    http    = _http()
    namespace = PokemonNamespace(
        fake_client(storage, http, ttl=86400.0, plan=Plan.STARTER),
    )
    try:
        with pytest.raises(PlanAccessError):
            await namespace.get_card(CARD["id"], pop_reports=True)
        with pytest.raises(PlanAccessError):
            await (
                _walk(namespace.get_all_cards(limit=None, graded_prices=True))
            )
        assert http.paths == []

        # And the caller who needs neither is served the card.
        assert (await namespace.get_card(CARD["id"])).id == CARD["id"]
    finally:
        await storage.close()


async def test_expansion_is_served_from_storage_on_the_second_get(namespace):
    http = namespace._client._http
    assert (await namespace.get_expansion(EXPANSION["id"])).id == EXPANSION["id"]
    await namespace.get_expansion(EXPANSION["id"])
    assert http.paths == [f"/pokemon/v1/expansions/{EXPANSION["id"]}"]


async def test_product_is_served_from_storage_on_the_second_get(namespace):
    http    = namespace._client._http
    path    = f"/pokemon/v1/sealed/{PRODUCT["id"]}"
    fetched = (await namespace.get_product(PRODUCT["id"]))
    assert fetched.name == PRODUCT["name"]
    # Equality covers the whole round trip: images, variants, prices, trends.
    assert (await namespace.get_product(PRODUCT["id"])) == fetched
    assert http.paths == [path]
    assert await namespace._client._storage.responses.get(path) is not None


async def test_a_fetch_writes_both_the_record_and_the_body(namespace):
    storage = namespace._client._storage
    await namespace._cards.fetch(CARD["id"])
    # What came back is always stored, both halves of it.
    assert await namespace._cards._repository.get_card(CARD["id"]) is not None
    assert await storage.responses.get(CARD_KEY) is not None


async def test_expansion_cards_are_paged_then_served_from_storage(namespace):
    http    = namespace._client._http
    storage = namespace._client._storage

    fetched = (await namespace.get_expansion_cards(EXPANSION_ID))
    assert len(fetched) == len(EXPANSION_CARDS)
    # 101 cards at 100 a page is two requests, so two credits.
    assert http.paths == [EXPANSION_CARDS_PATH] * 2
    # Each page is keyed by its own parameters, so neither overwrote the other.
    assert await storage.responses.get(page_key(EXPANSION_CARDS_PATH, 1))
    assert await storage.responses.get(page_key(EXPANSION_CARDS_PATH, 2))

    again = (await namespace.get_expansion_cards(EXPANSION_ID))
    assert sorted(c.id for c in again) == sorted(c.id for c in fetched)
    assert len(http.paths) == 2  # the second call spent nothing


async def _walk(records, stop: int | None = None) -> list[str]:
    """The IDs an async iterator yields, abandoned after `stop` of them."""
    held: list[str] = []
    async for record in records:
        held.append(record.id)
        if len(held) == stop:
            break
    return held


async def test_all_cards_are_paged_then_served_from_storage(namespace):
    http = namespace._client._http

    fetched = (await _walk(namespace.get_all_cards(limit=None)))
    assert len(fetched) == len(EXPANSION_CARDS)
    assert http.paths == [ALL_CARDS_PATH] * 2

    again = (await _walk(namespace.get_all_cards(limit=None)))
    assert sorted(again) == sorted(fetched)
    assert len(http.paths) == 2  # the second call spent nothing


async def test_no_limit_is_the_default_and_it_walks_the_whole_catalogue(
    namespace,
):
    # Pokemon used to cap this at 100 where the other five games did
    # not, which was an accident of which copied file the author opened.
    # The cap is gone rather than spread: one default, unbounded, and
    # `limit` is how a caller bounds it at the call site -- see
    # docs/proposals/v4/complete/001-collapse-per-domain-copies.md,
    # open question 1.
    http    = namespace._client._http
    storage = namespace._client._storage

    assert len((await _walk(namespace.get_all_cards()))) == len(EXPANSION_CARDS)
    # 101 cards is two pages, so two credits.
    assert http.paths == [ALL_CARDS_PATH] * 2
    # And a walk that held the whole catalogue may claim it.
    assert await storage.coverage.is_complete(ALL_CARDS_PATH, 101)


async def test_a_limited_walk_yields_only_what_was_asked_of_a_bought_page(namespace):
    # Pages are bought whole: 10 cards asked for is still a page paid for,
    # and the other 90 are kept rather than thrown away.
    assert len((await _walk(namespace.get_all_cards(limit=10)))) == 10
    assert namespace._client._http.paths == [ALL_CARDS_PATH]
    assert await namespace._cards._repository.count_cards() == 100


async def test_a_complete_catalogue_serves_a_limited_walk_for_nothing(namespace):
    http = namespace._client._http
    await _walk(namespace.get_all_cards(limit=None))

    assert len((await _walk(namespace.get_all_cards(limit=5)))) == 5
    assert len(http.paths) == 2  # the two pages of the first walk, and no more


@pytest.mark.parametrize("limit", [0, -1])
async def test_a_card_limit_below_one_is_refused_before_it_costs_a_credit(
    namespace, limit,
):
    with pytest.raises(ValueError, match="limit must be at least 1"):
        await _walk(namespace.get_all_cards(limit=limit))
    assert namespace._client._http.paths == []


async def storage_is_complete(namespace) -> bool:
    return await namespace._client._storage.coverage.is_complete(ALL_CARDS_PATH, 101)


async def test_a_complete_walk_claims_the_catalogue(namespace):
    # Every page carried `include`, so a complete walk is a complete
    # walk: there is no second, richer shape left to buy.
    await _walk(namespace.get_all_cards(limit=None))
    assert await storage_is_complete(namespace)


async def test_a_swept_expansion_is_not_the_whole_catalogue(namespace):
    """Coverage is per scope: one swept expansion does not answer get_all."""
    http = namespace._client._http
    await namespace.get_expansion_cards(EXPANSION_ID)
    assert (await _walk(namespace.get_all_cards(limit=None)))
    assert http.paths.count(ALL_CARDS_PATH) == 2


async def test_partly_held_expansion_is_still_fetched(namespace):
    http = namespace._client._http

    # One card of the expansion is local, but no sweep has recorded what the
    # expansion holds, so the cards already present must not pass for all.
    await namespace.get_card(CARD["id"])
    assert (await namespace.get_expansion_cards(EXPANSION_ID))
    assert http.paths.count(EXPANSION_CARDS_PATH) == 2


async def test_the_expansion_collection_is_yielded_one_at_a_time(namespace):
    assert (await _walk(namespace.get_all_expansions())) == EXPANSION_IDS
    # 101 expansions at 100 a page is two requests, so two credits.
    assert namespace._client._http.paths == [ALL_EXPANSIONS_PATH] * 2


async def test_the_second_expansion_walk_is_served_from_storage(namespace):
    await _walk(namespace.get_all_expansions())
    again = (await _walk(namespace.get_all_expansions()))

    assert sorted(again) == sorted(EXPANSION_IDS)
    paths = namespace._client._http.paths
    assert len(paths) == 2  # the second spent nothing


async def test_an_abandoned_expansion_walk_is_not_the_whole_collection(namespace):
    assert (await
        _walk(namespace.get_all_expansions(), stop=1)
    ) == EXPANSION_IDS[:1]

    # The page that expansion came from is written, but no coverage row
    # claims the collection is complete, so the next walk still finishes it.
    assert len(await namespace._expansions._repository.get_all_expansions()) == 100
    assert not await namespace._client._storage.coverage.is_complete(
        ALL_EXPANSIONS_PATH, 101,
    )
    assert (await _walk(namespace.get_all_expansions())) == EXPANSION_IDS


async def test_expansions_a_card_sweep_wrote_do_not_pass_for_the_collection(namespace):
    """A card carries its expansion, so the table fills without a sweep."""
    http = namespace._client._http
    await _walk(namespace.get_all_cards(limit=None))
    assert await namespace._expansions._repository.get_all_expansions()  # written free

    assert (await _walk(namespace.get_all_expansions())) == EXPANSION_IDS
    assert http.paths.count(ALL_EXPANSIONS_PATH) == 2


async def test_fetch_all_expansions_writes_every_record_and_the_coverage_row(namespace):
    storage    = namespace._client._storage
    walked     = (await _walk(namespace._expansions.fetch_all()))
    expansions = namespace._expansions._repository
    assert len(await expansions.get_all_expansions()) == len(walked)
    assert await storage.coverage.is_complete(ALL_EXPANSIONS_PATH, len(walked))


async def test_fetch_by_expansion_writes_every_record_and_the_coverage_row(namespace):
    storage = namespace._client._storage
    cards   = (await namespace._cards.fetch_by_expansion(EXPANSION_ID))
    assert await namespace._cards._repository.get_expansion_cards(EXPANSION_ID) == cards
    assert await storage.coverage.is_complete(EXPANSION_CARDS_PATH, len(cards))


# Storing the body before any model sees it


# An enum value the library has never heard of is kept raw and logged
# rather than rejected, per lib/test_enums.py. A broken shape is
# what still rejects a payload.
BAD_CARD = {**CARD, "variants": "not a list of variants"}


async def test_a_payload_the_models_reject_is_still_stored(namespace):
    http    = namespace._client._http
    storage = namespace._client._storage
    path    = f"/pokemon/v1/cards/{CARD["id"]}"
    http.overrides[path] = BAD_CARD

    with pytest.raises(ModelValidationError):
        await namespace.get_card(CARD["id"])

    stored = await storage.responses.get(CARD_KEY)
    assert stored is not None
    assert BAD_CARD["variants"] in stored.body
    assert await namespace._cards._repository.get_card(CARD["id"]) is None


async def test_a_rejected_payload_is_not_paid_for_twice(namespace):
    http = namespace._client._http
    path = f"/pokemon/v1/cards/{CARD["id"]}"
    http.overrides[path] = BAD_CARD

    for _ in range(3):
        with pytest.raises(ModelValidationError):
            await namespace.get_card(CARD["id"])

    # It fails the same way every time, on one credit.
    assert http.paths == [path]


async def test_a_card_the_api_has_no_record_of_raises(namespace):
    """
    `get_card` promises the card its ID names, so a 404 breaks the
    promise and stops at the lookup rather than returning `None` for
    something later to fail on.
    """
    http = namespace._client._http

    async def not_found(path, params=None):
        raise NotFoundError("pokemon", "cards", path.rsplit("/", 1)[-1])

    http.get = not_found

    with pytest.raises(NotFoundError) as caught:
        await namespace.get_card("does-not-exist")

    assert caught.value.id == "does-not-exist"


async def test_a_card_with_no_record_is_revalidated_from_the_stored_body(namespace):
    """The enum fix, modelled: the record is missing, the body is not."""
    http    = namespace._client._http
    storage = namespace._client._storage
    path    = f"/pokemon/v1/cards/{CARD["id"]}"

    await namespace.get_card(CARD["id"])
    # Stand in for a payload that only validates once the library catches up.
    async with storage.transaction():
        await storage.execute("DELETE FROM scrydex_pokemon_cards")

    assert (await namespace.get_card(CARD["id"])).id == CARD["id"]
    assert http.paths == [path]
    assert await namespace._cards._repository.get_card(CARD["id"]) is not None


async def test_fetch_ignores_a_stored_body_by_default(namespace):
    http = namespace._client._http
    await namespace._cards.fetch(CARD["id"])
    await namespace._cards.fetch(CARD["id"])
    assert len(http.paths) == 2  # a fetch means a request


async def test_an_interrupted_sweep_resumes_on_the_stored_pages(namespace):
    http = namespace._client._http

    await namespace._cards.fetch_by_expansion(EXPANSION_ID)
    assert len(http.paths) == 2

    # Pages bought, records gone: what a validation failure leaves behind
    # once the bodies have been committed and nothing has parsed them.
    storage = namespace._client._storage
    async with storage.transaction():
        await storage.execute("DELETE FROM scrydex_pokemon_cards")

    cards = (await namespace.get_expansion_cards(EXPANSION_ID))
    assert len(cards) == len(EXPANSION_CARDS)
    assert len(http.paths) == 2  # the sweep finished for free


async def test_request_key_matches_what_the_store_was_written_under(namespace):
    storage = namespace._client._storage
    await namespace.get_expansion_cards(EXPANSION_ID)
    assert await storage.responses.get(
        page_key(EXPANSION_CARDS_PATH, 2),
    ) is not None


# Endpoint TTL


async def _store_aged_body(namespace, path, age: timedelta) -> None:
    """Put a body in the response store as though it was fetched long ago."""
    storage = namespace._client._storage
    response = ScrydexResponse(
        path       = path,
        params     = "",
        body       = json.dumps({"data": BODIES[path]}),
        fetched_at = datetime.now(UTC) - age,
    )
    async with storage.transaction():
        await storage.responses.upsert(response.to_stored("v1"))


async def test_a_stored_body_past_its_ttl_is_requested_again(namespace):
    path = f"/pokemon/v1/cards/{CARD["id"]}"
    await _store_aged_body(namespace, path, timedelta(days=2))
    await namespace._request(path)
    assert namespace._client._http.paths == [path]


async def test_an_infinite_ttl_replays_a_body_of_any_age(namespace):
    # What StorageConfig turns `endpoint_ttl=0` into.
    namespace._client.config.storage.endpoint_ttl = None
    path                                          = f"/pokemon/v1/cards/{CARD["id"]}"
    await _store_aged_body(namespace, path, timedelta(days=4000))
    await namespace._request(path)
    assert namespace._client._http.paths == []


# Entity TTL


@pytest.fixture
def expiring(db_path):
    """A namespace whose stored rows last a minute rather than forever."""
    storage = ScrydexStorage(db_path)
    yield PokemonNamespace(
        fake_client(storage, _http(), ttl=86400.0, entity_ttl=60.0),
    )
    asyncio.run(storage.close())


async def _age_card(namespace, age: timedelta) -> None:
    """Backdate the stored card, the way an hour of real time would."""
    storage = namespace._client._storage
    async with storage.transaction():
        await storage.execute(
            "UPDATE scrydex_pokemon_cards SET fetched_at = ? WHERE id = ?",
            ((datetime.now(UTC) - age).isoformat(), CARD["id"]),
        )


async def test_a_row_inside_its_entity_ttl_is_served_from_storage(expiring):
    http = expiring._client._http
    await expiring.get_card(CARD["id"])
    await _age_card(expiring, timedelta(seconds=30))

    assert (await expiring.get_card(CARD["id"])).id == CARD["id"]
    assert len(http.paths) == 1


async def test_a_row_past_its_entity_ttl_is_rebuilt_from_the_stored_body(expiring):
    http = expiring._client._http
    await expiring.get_card(CARD["id"])
    await _age_card(expiring, timedelta(minutes=2))

    # The row is stale, so it reads as absent and the card is fetched
    # again -- but the body it was parsed from lives in its own store
    # under its own TTL, and replaying one costs nothing. A stale row is
    # re-derived for free for as long as its body stands.
    assert (await expiring.get_card(CARD["id"])).id == CARD["id"]
    assert len(http.paths) == 1
    # And the row is written back, so it is fresh again.
    assert await expiring._cards._repository.get_card(CARD["id"]) is not None


async def test_a_stale_row_with_a_stale_body_is_bought_again(expiring):
    http = expiring._client._http
    await expiring.get_card(CARD["id"])
    await _age_card(expiring, timedelta(minutes=2))
    # Neither store has anything left to answer with.
    expiring._client.config.storage.endpoint_ttl = timedelta(0)

    assert (await expiring.get_card(CARD["id"])).id == CARD["id"]
    assert len(http.paths) == 2


async def test_the_default_entity_ttl_serves_a_row_of_any_age(namespace):
    http = namespace._client._http
    await namespace.get_card(CARD["id"])
    await _age_card(namespace, timedelta(days=4000))

    assert (await namespace.get_card(CARD["id"])).id == CARD["id"]
    assert len(http.paths) == 1


async def test_a_stale_row_does_not_count_towards_a_held_collection(expiring):
    http = expiring._client._http
    assert len((await expiring.get_expansion_cards(EXPANSION_ID))) == 101
    bought = len(http.paths)

    async with expiring._client._storage.transaction():
        await expiring._client._storage.execute(
            "UPDATE scrydex_pokemon_cards SET fetched_at = ?",
            ((datetime.now(UTC) - timedelta(minutes=2)).isoformat(),),
        )

    # The coverage row still claims the set; the rows under it no longer
    # answer for it, so the count reads short and the walk runs again.
    # With the page bodies expired too, running it again costs credits --
    # which is what proves the stale rows did not satisfy the coverage
    # check, since a satisfied one sends nothing at all.
    expiring._client.config.storage.endpoint_ttl = timedelta(0)
    assert len((await expiring.get_expansion_cards(EXPANSION_ID))) == 101
    assert len(http.paths) == bought * 2


# No database


async def test_no_database_writes_nothing_to_disk_and_still_serves(tmp_path):
    from scrydex.config import ScrydexConfig

    config = ScrydexConfig(
        api_key="k", team_id="t", storage={"enabled": False},
    )
    assert config.storage.enabled is False

    storage   = ScrydexStorage(":memory:")
    namespace = PokemonNamespace(fake_client(storage, _http(), ttl=86400.0))
    try:
        assert (await namespace.get_card(CARD["id"])).id == CARD["id"]
        # What came back was stored, as it always is -- in a database
        # that leaves no file behind it.
        assert await namespace._cards._repository.get_card(CARD["id"]) is not None
        assert list(tmp_path.iterdir()) == []
    finally:
        await storage.close()


async def test_sync_catalog_counts_the_products_in(namespace):
    # `Namespace.sync_catalog` buys products only where the game
    # declares a `product_model`; the four without one report
    # `products=0`, and the two with one count them here.
    result = await namespace.sync_catalog()
    assert result.cards == len(EXPANSION_CARDS)
    assert result.expansions == len(EXPANSIONS)
    assert result.products == len(ALL_PRODUCTS)


async def test_sync_catalog_scoped_to_one_expansion(namespace):
    http   = namespace._client._http
    result = await namespace.sync_catalog(expansion_id=EXPANSION_ID)
    # The expansion first, at one credit, so a bad ID raises before the
    # credit-a-page walks start.
    assert http.paths[0] == f"/pokemon/v1/expansions/{EXPANSION_ID}"
    assert result.expansions == 1
    assert result.cards == len(EXPANSION_CARDS)
    # This expansion has no sealed products in the fixture, and 0 is
    # what that costs.
    assert result.products == 0


async def test_sync_catalog_buys_each_collection_once(namespace):
    # The counts above, and the language paths in test_languages.py,
    # both read as correct when a collection is swept twice and the
    # first result thrown away. Only the pages bought say otherwise:
    # `max_age=None` puts no freshness guard on the second sweep, so it
    # is paid for in full.
    http = namespace._client._http
    await namespace.sync_catalog()

    # Two pages each: every one of the three collections holds just
    # over a page of records.
    assert http.paths.count(ALL_EXPANSIONS_PATH) == 2
    assert http.paths.count(ALL_CARDS_PATH) == 2
    assert http.paths.count(ALL_PRODUCTS_PATH) == 2
