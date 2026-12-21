"""`search_expansions` and `search_products`: the engine off the cards.

Offline. The same `SearchQuery` against two more resources, which is the
point -- what was missing per resource was a params entry, a `query`
classmethod, one repository read and one resource method, not a second
engine.

Two routing rules differ from the card search, and each has a test that
holds it:

* an expansion collection is never permanently complete, because the API
  may hold a set the database has never seen and no row count can tell,
  so a free answer is age-bounded and `complete` is `False` either way;
* a product collection is never complete at all -- products of an
  expansion are released over time -- so `local=None` always buys.
"""
from __future__ import annotations
from datetime import (
    timedelta,
    datetime,
    UTC,
)
import asyncio

import pytest

from scrydex.errors import QueryError
from scrydex.pokemon import (
    PokemonNamespace,
    PokemonProduct,
    PokemonCard,
    Subtype,
)
from scrydex.query import (
    SearchQuery,
    has_all,
    Source,
    exact,
)
from scrydex.storage import (
    ExpansionRepository,
    ProductRepository,
    CardRepository,
    ScrydexStorage,
)

from support.payloads import (
    payload,
    stamped,
)
from support.fakes import (
    fake_client,
    FakeHTTP,
)


CARD      = payload("card")
EXPANSION = payload("expansion")
PRODUCT   = payload("product")

EXPANSIONS_PATH = "/pokemon/v1/expansions"
PRODUCTS_PATH   = "/pokemon/v1/sealed"

EXPANSIONS = [
    stamped({**EXPANSION, "id": "base1", "name": "Base Set"}),
    stamped({**EXPANSION, "id": "base2", "name": "Jungle"}),
]
PRODUCTS = [stamped({**PRODUCT, "id": "p1"})]


@pytest.fixture
def namespace(db_path):
    """Yield a factory for seeded namespaces with offline HTTP."""
    opened: list[ScrydexStorage] = []

    async def build(*, age: timedelta | None = timedelta()):
        """Seed collections and optional expansion sweep metadata.

        Parameters
        ----------
        age : `timedelta` | `None`
            Time since the expansion sweep. `None` omits the coverage row.
        """
        storage = ScrydexStorage(db_path)
        opened.append(storage)
        cards = CardRepository(
            storage.connection, "scrydex_pokemon", PokemonCard,
        )
        expansions = ExpansionRepository(storage.connection, "scrydex_pokemon")
        products = ProductRepository(
            storage.connection, "scrydex_pokemon", PokemonProduct,
        )
        async with storage.transaction():
            for record in EXPANSIONS:
                await expansions.upsert_expansion(record)
            for record in PRODUCTS:
                await products.upsert_product(record)
            await cards.upsert_card(stamped(CARD))
            if age is not None:
                await storage.coverage.upsert(
                    EXPANSIONS_PATH, len(EXPANSIONS), datetime.now(UTC) - age,
                )
        http = FakeHTTP(
            collections = {
                EXPANSIONS_PATH: EXPANSIONS,
                PRODUCTS_PATH:   PRODUCTS,
            },
        )
        return PokemonNamespace(fake_client(storage, http)), http, storage

    yield build

    for storage in opened:
        asyncio.run(storage.close())


# Expansions

async def test_a_local_expansion_search_matches_and_names_its_source(namespace):
    """Return matching local expansions with local source and freshness
    metadata.
    """
    built, http, _ = await namespace()

    results = built.search_expansions(id=exact("base1"), local=True)
    found   = await results.to_list()

    assert [expansion.id for expansion in found] == ["base1"]
    assert http.paths == []
    assert results.source is Source.LOCAL
    # Never claimable for a collection the API can add to.
    assert results.complete is False
    assert results.as_of is not None


async def test_an_api_expansion_search_sends_the_rendered_query(namespace):
    """Send the rendered expansion filter to the API."""
    built, http, _ = await namespace()

    await built.search_expansions(id=exact("base1"), local=False).to_list()

    assert http.paths == [EXPANSIONS_PATH]
    assert http.params[0]["q"] == '!id:"base1"'


async def test_an_expansion_search_writes_no_coverage_row(namespace):
    """Leave the expansion collection unclaimed after a filtered search."""
    built, _, storage = await namespace(age=None)

    await built.search_expansions(id=exact("base1"), local=False).to_list()

    # The matches are not the collection -- the same reason the card
    # search writes none.
    assert not await storage.coverage.is_complete(
        EXPANSIONS_PATH, len(EXPANSIONS),
    )


async def test_auto_serves_a_young_expansion_list_for_free(namespace):
    """Use a recent expansion sweep for automatic routing."""
    built, http, _ = await namespace(age=timedelta(hours=1))

    results = built.search_expansions(id=exact("base1"), local=None)
    await results.to_list()

    assert http.paths == []
    assert results.source is Source.LOCAL
    assert results.complete is False


@pytest.mark.parametrize(
    "age", [timedelta(days=3), None], ids=["old", "never"],
)
async def test_auto_buys_an_old_or_unswept_expansion_list(namespace, age):
    """Use the API when the expansion sweep is old or missing."""
    built, http, _ = await namespace(age=age)

    results = built.search_expansions(id=exact("base1"), local=None)
    await results.to_list()

    assert http.paths == [EXPANSIONS_PATH]
    assert results.source is Source.API


# Products

async def test_a_local_product_search_matches(namespace):
    """Find a matching product in local storage."""
    built, http, _ = await namespace()

    results = built.search_products(id=exact("p1"), local=True)
    found   = await results.to_list()

    assert [product.id for product in found] == ["p1"]
    assert http.paths == []
    assert results.source is Source.LOCAL


async def test_auto_always_buys_a_product_search(namespace):
    """Use the API by default for product searches."""
    built, http, _ = await namespace()

    # Every product the database holds matches, and it still buys: the
    # set of products of an expansion grows over time, so "all of them"
    # is not a claim the database can make.
    results = built.search_products(id=exact("p1"), local=None)
    await results.to_list()

    assert http.paths == [PRODUCTS_PATH]
    assert results.source is Source.API


async def test_a_product_search_writes_no_coverage_row(namespace):
    """Leave the product collection unclaimed after a filtered search."""
    built, _, storage = await namespace()

    await built.search_products(id=exact("p1"), local=False).to_list()

    assert not await storage.coverage.is_complete(
        PRODUCTS_PATH, len(PRODUCTS),
    )


# has_all

async def test_has_all_matches_only_a_list_holding_every_value(namespace):
    """Require all requested list values to match a stored card."""
    # The seeded card carries ["Stage 2", "MEGA", "ex"], so two of them
    # match it and `any_of`'s answer is not this one.
    built, _, _ = await namespace()

    async def ids(*subtypes):
        results = built.search_cards(subtypes=has_all(*subtypes), local=True)
        return [card.id for card in await results.to_list()]

    assert await ids(Subtype.STAGE_2, Subtype.MEGA) == [CARD["id"]]
    # One value it does not carry is enough to exclude it, where
    # `any_of` would still have matched on the other.
    assert await ids(Subtype.STAGE_2, Subtype.BASIC) == []


def test_has_all_has_no_api_form():
    """Reject API rendering for the all-values operator."""
    query = SearchQuery(PokemonCard, {"subtypes": has_all(Subtype.BASIC)})
    with pytest.raises(QueryError, match="local=True"):
        query.to_q()
