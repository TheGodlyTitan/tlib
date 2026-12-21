"""`search_cards` against the API: what is sent, and what is not written.

Offline. A hundred and one synthetic Pokemon cards over the one recorded
payload, which is the smallest match that needs a second page.

Three of these are credit-safety tests rather than behaviour tests. A
search that wrote a coverage row would tell `get_all_cards` that its
matches are the whole catalogue, and the catalogue would then be served
from storage, free and wrong, forever. A `first` that bought two pages
would double the cost of every "is there one of these" call. And a query
the models refuse has to be refused before a request is sent, because
the API ignores a parameter it cannot read and bills the page in full.
"""
from __future__ import annotations
import asyncio

import pytest

from scrydex.errors import QueryError
from scrydex.pokemon import (
    PokemonNamespace,
    Rarity,
)
from scrydex.query import (
    SearchResults,
    startswith,
    Source,
)
from scrydex.storage import ScrydexStorage

from support.payloads import payload
from support.fakes import (
    fake_client,
    FakeHTTP,
)


CARDS_PATH = "/pokemon/v1/cards"

CARD = payload("card")

CARDS = [{**CARD, "id": f"base1-{n}"} for n in range(1, 102)]
IDS   = [card["id"] for card in CARDS]


@pytest.fixture
def namespace(db_path):
    """Yield a Pokemon namespace with an offline recording transport."""
    storage = ScrydexStorage(db_path)
    client = fake_client(
        storage, FakeHTTP(collections={CARDS_PATH: CARDS}), ttl=86400.0,
    )
    yield PokemonNamespace(client)
    asyncio.run(storage.close())


# One search, written once: the fields every test below filters by.
FILTER = {"name": startswith("Char"), "rarity": Rarity.RARE}


async def test_a_search_sends_the_rendered_query_as_q(namespace):
    """Send the rendered filter alongside the pagination parameters."""
    await namespace.search_cards(**FILTER).to_list()

    sent = namespace._client._http.params[0]
    assert sent["q"] == "!rarity:Rare name:Char*"
    # The query rides under the pagination rather than replacing it.
    assert sent["page"] == 1
    assert sent["page_size"] == 100


async def test_a_search_walks_every_page_of_its_matches(namespace):
    """Deliver every match across two API pages."""
    found = [card.id async for card in namespace.search_cards(**FILTER)]

    assert found == IDS
    # 101 matches at 100 a page is two requests, so two credits.
    assert namespace._client._http.paths == [CARDS_PATH] * 2


async def test_the_matched_cards_are_written_to_the_cards_table(namespace):
    """Persist the matched cards in the card repository."""
    await namespace.search_cards(**FILTER).to_list()

    assert await namespace._cards._repository.count_cards() == len(CARDS)


async def test_a_search_writes_no_coverage_row(namespace):
    """Leave catalogue coverage unclaimed after a filtered search."""
    await namespace.search_cards(**FILTER).to_list()

    # A filtered walk cannot vouch for the whole catalogue.
    assert not await namespace._client._storage.coverage.is_complete(
        CARDS_PATH, len(CARDS), features=(),
    )


async def test_first_sends_one_request_rather_than_two(namespace):
    """Request one page when reading only the first match."""
    card = await namespace.search_cards(**FILTER).first()

    assert card is not None
    assert namespace._client._http.paths == [CARDS_PATH]


async def test_an_unknown_field_is_refused_with_no_request_attempted(namespace):
    """Reject an unknown filter field before any request."""
    with pytest.raises(QueryError):
        namespace.search_cards(nmae="Charizard")

    assert namespace._client._http.paths == []


async def test_no_field_at_all_is_refused_rather_than_bought(namespace):
    """Reject an empty search before any request."""
    # The whole collection by another name: `get_all_cards` is the call
    # that walks one, and it says so.
    with pytest.raises(QueryError):
        namespace.search_cards()

    assert namespace._client._http.paths == []


async def test_search_cards_returns_results_rather_than_a_coroutine(namespace):
    """Return an iterable results object directly from the search call."""
    # Which is what makes both `async for ...` and `await ....to_list()`
    # read the way the example writes them.
    assert isinstance(namespace.search_cards(**FILTER), SearchResults)


async def test_an_identical_search_replays_the_pages_it_paid_for(namespace):
    """Reuse the paid pages when repeating an identical search."""
    await namespace.search_cards(**FILTER).to_list()
    paths = namespace._client._http.paths
    paid  = len(paths)

    await namespace.search_cards(**FILTER).to_list()

    after = namespace._client._http.paths
    assert len(after) == paid


# Cost and provenance


async def test_the_source_is_known_before_anything_is_pulled(namespace):
    """Expose an explicit source before fetching result metadata."""
    # `local=False` is the caller naming the source, so it is known at
    # the call; under the default `local=None` it is the SDK's choice
    # and is published when the walk starts -- see
    # ``tests/unit/query/test_routing.py``.
    results = namespace.search_cards(**FILTER, local=False)

    assert results.source is Source.API
    # The envelope that carries them has not been bought yet.
    assert results.total_count is None
    assert results.as_of is None
    assert results.complete is False

    assert namespace._client._http.paths == []


async def test_the_match_count_is_published_once_page_one_is_paid_for(
    namespace,
):
    """Publish the API match count after loading the first page."""
    results = namespace.search_cards(**FILTER)
    await results.first()

    assert results.total_count == len(CARDS)
    assert results.as_of is not None
    # One page of a two-page match is not the match.
    assert results.complete is False


async def test_a_walk_read_to_the_end_reports_complete(namespace):
    """Mark a fully consumed API walk complete."""
    results = namespace.search_cards(**FILTER)
    await results.to_list()

    assert results.complete is True
    assert results.total_count == len(CARDS)


async def test_a_limit_caps_the_pages_bought_and_the_cards_yielded(namespace):
    """Enforce the item limit before requesting a second page."""
    results = namespace.search_cards(**FILTER, limit=1)
    found   = await results.to_list()

    assert [card.id for card in found] == IDS[:1]
    assert namespace._client._http.paths == [CARDS_PATH]
    assert results.complete is False


async def test_a_limit_of_zero_is_refused_before_a_page_is_bought(namespace):
    """Reject a zero item limit before any request."""
    with pytest.raises(ValueError, match="at least 1"):
        namespace.search_cards(**FILTER, limit=0)

    assert namespace._client._http.paths == []


async def test_a_plain_catalogue_sweep_still_writes_its_coverage_row(namespace):
    """Record catalogue coverage after an unfiltered sweep."""
    # The branch search added is on `q`, so the unfiltered walk is
    # untouched.
    await namespace.sync_cards()

    assert await namespace._client._storage.coverage.is_complete(
        CARDS_PATH, len(CARDS), features=(),
    )
