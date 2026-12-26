"""`local=True`: the same query, answered from the stored payloads.

A seeded temporary database, and a client of a `FakeAPI` that records any
request. The offline client is one whose session refuses to send.

The date test is the one worth reading twice. Storage writes the payload
the API sent, *before* `ApiDate` normalises it, so a stored
``release_date`` holds whichever separator arrived -- and both arrive:
``base1-4`` is on record sending ``1999/01/09`` in one recording and
``1999-01-09`` in another. Because ``/`` is ``0x2F`` and ``-`` is
``0x2D``, comparing the two as text inverts the order and January sorts
after December. The compiler's `REPLACE` is what stops that, and the
test below fails without it.
"""
from __future__ import annotations
from datetime import date
import asyncio

import pytest

from scrydex.pokemon import (
    PokemonClient,
    PokemonCard,
    Subtype,
)
from scrydex.query import (
    contains,
    missing,
    any_of,
    before,
    Source,
    exact,
    gte,
)
from scrydex.storage import (
    CardRepository,
    ScrydexStorage,
)

from support.fake_api import FakeAPI
from support.payloads import (
    payload,
    stamped,
)
from support.stored import write


CARD = payload("card")


def _card(id: str, expansion_id: str, release_date: str, **fields) -> dict:
    """Build a synthetic card from the recorded payload."""
    record = {
        **CARD,
        "id": id,
        "expansion": {
            **CARD["expansion"],
            "id": expansion_id,
            "release_date": release_date,
        },
        **fields,
    }
    return stamped(record)


# Two expansions whose dates sort one way as text and the other as
# dates: January with slashes, December with dashes.
JANUARY  = _card(
    "jan-1", "jan", "2025/01/01",
    name="Charizard",
    hp="360",
    subtypes=["Stage 2", "MEGA", "ex"],
    evolves_from=["Charmeleon"],
)
DECEMBER = _card(
    "dec-1", "dec", "2025-12-01",
    name="Blastoise",
    hp="100",
    subtypes=["Basic"],
    rarity=None,
    evolves_from=[],
)
ANCIENT  = _card(
    "old-1", "old", "1999/01/09",
    name="Venusaur",
    hp="90",
    subtypes=["Stage 2"],
    evolves_from=None,
)

# The shared prefix distinguishes loose and exact identifier matches. Other
# field values keep this card outside the date, HP and attack matches.
JANUARY_2 = _card(
    "jan2-1", "jan2", "2026/12/01",
    name="Charmander",
    hp="10",
    subtypes=["Stage 1"],
    attacks=[],
    evolves_from=["Charmander"],
)

SEEDED = (JANUARY, DECEMBER, ANCIENT, JANUARY_2)


@pytest.fixture
def db(tmp_path):
    """Seed a closed database and return its path."""
    path = tmp_path / "test.db"

    async def seed() -> None:
        storage = ScrydexStorage(path)
        repo = CardRepository(
            storage.connection, "scrydex_pokemon", PokemonCard,
        )
        await write(storage, repo.upsert, *SEEDED)
        await storage.close()

    asyncio.run(seed())
    return path


@pytest.fixture
def api():
    """An API that records what it is asked."""
    return FakeAPI()


@pytest.fixture
def client(api, db):
    """Yield an offline client of the seeded database."""
    client = api.client(PokemonClient, storage={"db_path": db})

    client._runtime.api.offline = True
    yield client
    asyncio.run(client.close())


async def _ids(results) -> list[str]:
    return sorted(card.id for card in await results.to_list())


# What a local search matches

async def test_a_scalar_match(client):
    """Match a scalar field in a stored card."""
    assert await _ids(
        client.search_cards(name="Charizard"),
    ) == ["jan-1"]


async def test_a_nested_match(client):
    """Match a value at a nested JSON path."""
    # `dec` rather than `jan`: the loose form matches any id holding the
    # value, and `jan` is a prefix of `jan2` -- which is the exact test
    # below rather than this one.
    assert await _ids(
        client.search_cards(**{"expansion.id": "dec"}),
    ) == ["dec-1"]


async def test_exact_matches_the_whole_id_where_a_bare_string_does_not(
    client,
):
    """Match an entire identifier when the filter uses exact equality."""
    loose = client.search_cards(**{"expansion.id": "jan"})
    assert await _ids(loose) == ["jan-1", "jan2-1"]

    tight = client.search_cards(**{"expansion.id": exact("jan")})
    assert await _ids(tight) == ["jan-1"]


async def test_a_list_match(client):
    """Match an enum value within a stored list."""
    assert await _ids(
        client.search_cards(subtypes=Subtype.BASIC),
    ) == ["dec-1"]


async def test_a_match_through_a_list_of_sub_models(client):
    """Match a field inside a list of nested models."""
    assert await _ids(
        client.search_cards(**{"attacks.name": contains("Inferno")}),
    ) == ["dec-1", "jan-1", "old-1"]


async def test_a_numeric_range_over_a_string_typed_field(client):
    """Apply a numeric comparison to hit points stored as text."""
    # `PokemonCard.hp` is `str | None`, so without the cast this would
    # compare "360", "100" and "90" as text and answer "90".
    assert await _ids(
        client.search_cards(hp=gte(100)),
    ) == ["dec-1", "jan-1"]


async def test_missing_matches_an_empty_list_and_a_null_alike(client):
    """Treat both empty arrays and JSON null as missing list values."""
    # `dec-1` stores `[]` and `old-1` stores `null`; both mean empty,
    # because `ListOrEmpty` normalises only on validation, which is
    # after the payload was written.
    assert await _ids(
        client.search_cards(evolves_from=missing()),
    ) == ["dec-1", "old-1"]


async def test_missing_matches_a_null_scalar(client):
    """Match a JSON null in a scalar field."""
    assert await _ids(
        client.search_cards(rarity=missing()),
    ) == ["dec-1"]


async def test_a_date_filter_compares_dates_and_not_bytes(client):
    """Compare dates chronologically across both stored separators."""
    # January with slashes matches; December with dashes does not. As
    # text the comparison inverts and neither would.
    assert await _ids(
        client.search_cards(
            **{"expansion.release_date": before(date(2025, 6, 1))},
        ),
    ) == ["jan-1", "old-1"]


async def test_nothing_matching_yields_nothing(client):
    """Yield an empty result when no stored card matches."""
    assert await _ids(
        client.search_cards(name="Mewtwo"),
    ) == []


# Which path is taken

async def test_a_local_answer_reports_its_source_and_its_age(client):
    """Publish the newest matched timestamp as local results are read."""
    results = client.search_cards(name="Charizard")

    assert results.source is Source.LOCAL
    # Nothing vouches for a hand-picked local search, and counting the
    # matches would be a second scan over them.
    assert results.as_of is None
    assert results.total_count is None

    found = await results.to_list()

    assert results.as_of == max(card.fetched_at for card in found)
    assert results.total_count is None
    assert results.complete is False


async def test_a_limit_caps_a_local_walk_too(client):
    """Stop a local walk at the requested item limit."""
    found = await client.search_cards(
        **{"attacks.name": contains("Inferno")},
        limit=1,
    ).to_list()

    assert len(found) == 1


async def test_a_local_client_searches_locally_without_being_asked(client):
    """Use local storage by default on an offline client."""
    assert await _ids(
        client.search_cards(name="Charizard"),
    ) == ["jan-1"]


async def test_local_true_on_a_full_client_sends_no_request(api, db):
    """Keep an explicitly local search offline on a full client."""
    client = api.client(PokemonClient, storage={"db_path": db})
    try:
        found = await client.search_cards(
            name="Charizard", local=True,
        ).to_list()
    finally:
        await client.close()

    assert [card.id for card in found] == ["jan-1"]
    assert api.requests == []
    assert api.usage_reads == 0


@pytest.mark.parametrize("local", [None, False, True])
async def test_an_offline_client_searches_locally_whatever_is_asked(
    client, api, local,
):
    """Answer from the database, since nothing can be bought."""
    results = client.search_cards(name="Charizard", local=local)

    assert results.source is Source.LOCAL
    assert await _ids(results) == ["jan-1"]
    assert api.requests == []


async def test_an_offline_client_takes_what_the_api_has_no_form_for(client):
    """Ignore `local=False` where there is no API to refuse the filter."""
    results = client.search_cards(
        name=any_of("Charizard", "Blastoise"), local=False,
    )

    assert await _ids(results) == ["dec-1", "jan-1"]


async def test_local_true_without_a_database_searches_what_is_in_memory(api):
    """Search the in-memory rows when storage is disabled."""
    client = api.client(PokemonClient)
    try:
        assert await client.search_cards(name="x", local=True).to_list() == []
    finally:
        await client.close()

    assert api.requests == []
