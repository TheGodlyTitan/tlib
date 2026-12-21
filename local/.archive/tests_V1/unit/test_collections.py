"""Collections, against the pages the stage 7 sweep paid for.

Nothing here invents a payload. The corpus under ``tests/fixtures/`` holds
the three real pages of ``/pokemon/v1/en/expansions`` — 100, 100 and 26 of
226 expansions — and that is the collection these tests walk, which is what
stage 8's second exit criterion asks for. They are scripted through
``mock_api``, below the real transport, so each page is a real request down
the whole request path of SPEC.md §2 and a real cache write on the way
back.

The full corpus-backed ``replay_client`` of testing.md is stage 9's. What
is here is the corpus read as files, which is all a page needs to be.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from scrydex_v1 import PaginatedResponse, PokemonClient, errors
from scrydex_v1.cache import CacheConfig, CacheTier
from scrydex_v1.cache.manager import cache_key
from scrydex_v1.pokemon import PokemonExpansion

from archive.tests.unit.test_resources import SENTINEL, USAGE

pytestmark = pytest.mark.anyio

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "responses" / "pokemon"


def payload(*parts: str) -> dict:
    """One corpus entry's payload — the response as the API sent it."""
    path = CORPUS.joinpath(*parts)
    return json.loads(path.read_text(encoding="utf-8"))["payload"]


EXPANSION_PAGES = [
    payload("expansions", f"_page-{number}.json") for number in (1, 2, 3)
]
EXPANSION_CARDS = payload("expansions", "base1", "cards", "_page-1.json")
SEALED = payload("sealed", "me1-s1.json")


@pytest.fixture
def build(mock_api, cache_db: Path):
    """A real client over the real transport over a scripted API.

    The same factory ``test_resources`` uses, and for the same reason: a
    developer's own ``SCRYDEX_*`` variables must not decide what these
    tests measure.
    """

    def factory(*script, **overrides):
        transport = mock_api(httpx.Response(200, json=USAGE), *script)
        client = PokemonClient(
            SENTINEL,
            "team-1",
            plan="starter",
            cache=CacheConfig(path=cache_db),
            transport=transport,
            language="en",
            **overrides,
        )
        return client, transport

    return factory


def pages(*responses: dict) -> list[httpx.Response]:
    return [httpx.Response(200, json=body) for body in responses]


def requested(transport) -> list[str]:
    return [
        str(request.url.copy_with(scheme="", host=""))
        for request in transport.requests
    ]


# --- One page ---------------------------------------------------------------


async def test_awaiting_all_returns_one_page(build) -> None:
    client, transport = build(*pages(EXPANSION_PAGES[0]))
    async with client:
        page = await client.expansions.all()

    assert isinstance(page, PaginatedResponse)
    assert (page.page, page.page_size, page.count, page.total_count) == (
        1,
        100,
        100,
        226,
    )
    assert page.total_pages == 3
    assert isinstance(page.data[0], PokemonExpansion)
    assert requested(transport)[1:] == [
        "/pokemon/v1/en/expansions?page=1&page_size=100"
    ]


async def test_all_sends_nothing_until_it_is_awaited(build) -> None:
    """``all()`` is free. Awaiting it is what spends."""
    client, transport = build(*pages(EXPANSION_PAGES[0]))
    async with client:
        collection = client.expansions.all()
        assert len(transport.requests) == 1  # the account read, and nothing else
        await collection

    assert len(transport.requests) == 2


async def test_a_page_is_cached_and_the_second_ask_sends_nothing(build) -> None:
    client, transport = build(*pages(EXPANSION_PAGES[0]))
    async with client:
        first = await client.expansions.all(page=1)
        again = await client.expansions.all(page=1)

    assert again.total_count == first.total_count
    assert len(transport.requests) == 2


async def test_each_page_is_its_own_cache_entry(build) -> None:
    """One page, one request, one credit, one row."""
    client, transport = build(*pages(*EXPANSION_PAGES))
    async with client:
        async for _ in client.expansions.all():
            pass
        rows, _ = await client.cache._run(
            "get", "SELECT key, tier FROM scrydex_records ORDER BY key"
        )

    assert [key for key, _ in rows] == [
        f"pokemon/v1/expansions?language=en&page={number}&page_size=100"
        for number in (1, 2, 3)
    ]
    assert {tier for _, tier in rows} == {CacheTier.LONG.value}


# --- The walk ---------------------------------------------------------------


async def test_the_walk_reaches_the_end_of_a_real_collection(build) -> None:
    """Stage 8's second exit criterion, against the pages stage 7 bought."""
    client, transport = build(*pages(*EXPANSION_PAGES))
    async with client:
        walked = [expansion async for expansion in client.expansions.all()]

    assert len(walked) == 226
    assert all(isinstance(one, PokemonExpansion) for one in walked)
    # Three pages, in order, and the account read before them.
    assert requested(transport) == [
        "/account/v1/usage",
        *(
            f"/pokemon/v1/en/expansions?page={number}&page_size=100"
            for number in (1, 2, 3)
        ),
    ]


async def test_a_second_walk_makes_no_request(build) -> None:
    client, transport = build(*pages(*EXPANSION_PAGES))
    async with client:
        first = [one.id async for one in client.expansions.all()]
        sent = len(transport.requests)
        second = [one.id async for one in client.expansions.all()]

    assert second == first
    assert len(transport.requests) == sent


async def test_the_walk_costs_one_credit_a_page(build) -> None:
    client, _ = build(*pages(*EXPANSION_PAGES))
    async with client:
        async for _ in client.expansions.all():
            pass
        tracker = client._usage.tracker

    # The account read is free; three pages at one credit each, on top of
    # the two the recorded account had already consumed.
    assert tracker.consumed == 5
    assert tracker.reserved == 0
    assert tracker.endpoints["pokemon/expansions"] == 3


async def test_breaking_out_of_a_walk_pays_for_the_pages_read(build) -> None:
    client, transport = build(*pages(*EXPANSION_PAGES))
    async with client:
        async for _ in client.expansions.all():
            break

    assert len(transport.requests) == 2  # the account read and page one


async def test_a_page_the_api_misnumbers_is_a_pagination_error(build) -> None:
    """The parameters are echoed back, so a mismatch means the walk is lost."""
    client, _ = build(*pages({**EXPANSION_PAGES[0], "page": 7}))
    async with client:
        with pytest.raises(errors.PaginationError):
            await client.expansions.all(page=1)


async def test_a_page_that_does_not_parse_keeps_the_payload(build) -> None:
    broken = {**EXPANSION_PAGES[0], "total_count": "many"}
    client, _ = build(*pages(broken))
    async with client:
        with pytest.raises(errors.ModelValidationError) as raised:
            await client.expansions.all()

    assert raised.value.raw_data == broken


# --- by_expansion -----------------------------------------------------------


async def test_by_expansion_reads_the_sub_resource_path(build) -> None:
    client, transport = build(*pages(EXPANSION_CARDS))
    async with client:
        page = await client.cards.by_expansion("base1")

    assert page.total_count == 102
    assert page.data[0].expansion.id == "base1"
    assert requested(transport)[1:] == [
        "/pokemon/v1/en/expansions/base1/cards?page=1&page_size=100"
    ]


async def test_by_expansion_keys_the_cache_by_the_path_it_read(build) -> None:
    """The corpus recorded this key, and the SDK has to agree with it.

    The corpus recorded it before the version was a segment, and
    ``fixture_corpus`` brings it forward by the same rewrite the database
    migration performs — so what both agree on now carries ``v1``.
    """
    client, _ = build(*pages(EXPANSION_CARDS))
    async with client:
        await client.cards.by_expansion("base1")
        key = cache_key(
            "pokemon",
            "expansions/base1/cards",
            version="v1",
            language="en",
            params={"page": 1, "page_size": 100},
        )
        assert await client.cache.get(key) == EXPANSION_CARDS


async def test_by_expansion_and_all_are_different_cache_entries(build) -> None:
    client, transport = build(*pages(EXPANSION_CARDS, EXPANSION_CARDS))
    async with client:
        await client.cards.by_expansion("base1")
        await client.cards.all()

    assert len(transport.requests) == 3


# --- Availability -----------------------------------------------------------


def test_only_the_resources_the_api_serves_have_collection_methods(build) -> None:
    """A 404 that cost a credit is what the missing method prevents."""
    client, _ = build()
    assert hasattr(client.cards, "all")
    assert hasattr(client.cards, "by_expansion")
    assert hasattr(client.expansions, "all")
    assert not hasattr(client.expansions, "by_expansion")
    assert not hasattr(client.sealed, "all")
    assert not hasattr(client.listings, "all")


# --- Query parameters -------------------------------------------------------


async def test_an_unrecognised_parameter_is_rejected_and_never_sent(build) -> None:
    """The API ignores what it does not recognise and bills for the page.

    So the signature is the validation: ``page`` and ``page_size`` are the
    whole documented vocabulary, and anything else cannot reach a request
    object.
    """
    client, transport = build()
    async with client:
        with pytest.raises(TypeError):
            client.expansions.all(sort="name")
        with pytest.raises(TypeError):
            client.cards.by_expansion("base1", filter="rare")

    assert len(transport.requests) == 1  # the account read, and nothing else


@pytest.mark.parametrize(
    "arguments",
    [
        {"page": 0},
        {"page": -1},
        {"page_size": 0},
        {"page_size": 101},
        {"page_size": -5},
    ],
)
async def test_a_parameter_out_of_range_is_rejected_and_never_sent(
    build, arguments
) -> None:
    client, transport = build()
    async with client:
        with pytest.raises(ValueError):
            client.expansions.all(**arguments)

    assert len(transport.requests) == 1


async def test_the_page_size_is_sent_as_asked(build) -> None:
    client, transport = build(*pages({**EXPANSION_PAGES[0], "page_size": 25}))
    async with client:
        await client.expansions.all(page_size=25)

    assert requested(transport)[1:] == [
        "/pokemon/v1/en/expansions?page=1&page_size=25"
    ]


# --- Language ---------------------------------------------------------------


async def test_a_collection_in_another_language_is_another_entry(build) -> None:
    client, transport = build(*pages(EXPANSION_PAGES[0], EXPANSION_PAGES[0]))
    async with client:
        await client.expansions.all(page=1)
        await client.expansions.all(page=1, language="ja")

    assert requested(transport)[1:] == [
        "/pokemon/v1/en/expansions?page=1&page_size=100",
        "/pokemon/v1/ja/expansions?page=1&page_size=100",
    ]


# --- The record resources ---------------------------------------------------


async def test_the_sealed_resource_returns_a_product(build) -> None:
    """The one real sealed record this project holds, through the real path."""
    client, transport = build(httpx.Response(200, json={"data": SEALED}))
    async with client:
        product = await client.sealed.get("me1-s1")

    assert product.name == "Mega Evolution Booster Pack"
    assert product.expansion.code == "MEG"
    assert product.variants[0].prices[0].currency == "USD"
    assert requested(transport)[1:] == ["/pokemon/v1/en/sealed/me1-s1"]


async def test_the_listings_resource_reads_the_listings_path(build) -> None:
    """Open Question 22: the shape is unverified, the path is not.

    The payload here is the SDK's own notes rather than a recorded
    response — the one model in v1.0 that has never met the API, because
    nothing the API serves carries a listing identifier to ask with.
    """
    listing = {
        "id": "3f1c1e9a-0000-4000-8000-000000000000",
        "source": "ebay",
        "card_id": "me2-125",
        "price": 41.0,
        "currency": "USD",
    }
    client, transport = build(httpx.Response(200, json={"data": listing}))
    async with client:
        found = await client.listings.get(listing["id"])

    assert found.card_id == "me2-125"
    assert requested(transport)[1:] == [f"/pokemon/v1/en/listings/{listing['id']}"]


async def test_a_listing_is_cached_in_the_short_tier(build) -> None:
    """cache.md's second row: prices, listings and market values expire."""
    client, _ = build(httpx.Response(200, json={"data": {"id": "abc"}}))
    async with client:
        await client.listings.get("abc")
        rows, _ = await client.cache._run(
            "get", "SELECT tier, expires_at FROM scrydex_records"
        )

    [(tier, expires)] = rows
    assert tier == CacheTier.SHORT.value
    assert expires is not None


async def test_every_resource_declares_only_the_five(build) -> None:
    """resources.md: path, model, tier, credits, requires. Nothing else.

    The mixins are bases, not declarations: ``all()`` and
    ``by_expansion()`` need the path, the model and the tier already stated
    here and ask for no sixth.
    """
    client, _ = build()
    for resource in (client.cards, client.expansions, client.sealed, client.listings):
        declared = {
            name for name in vars(type(resource)) if not name.startswith("__")
        }
        assert declared == {"path", "model", "tier", "credits", "requires"}
        assert (resource.credits, resource.requires) == (1, None)
