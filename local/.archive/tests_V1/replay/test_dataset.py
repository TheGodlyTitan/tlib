"""The dataset half of the cache, against the corpus that was paid for.

    | A card that arrived in a page is addressable by its id | replay |
    | A local filter answers from an index, with coverage    | replay |
    | A reassembled record equals the record the page carried | replay |

Every figure asserted here was measured against the committed corpus on
2026-11-13 and is written as a number rather than a formula, for the reason
``testing.md`` gives for the pagination canaries: a figure that drifts is a
fact about the corpus, and it should fail loudly and name itself rather than
being recomputed into agreement.

Measured, in this corpus: 232 records, of which 231 are pages; 16,941
distinct cards with their 226 distinct expansions; 1,435 cards of rarity
``Rare Holo``; 139 named ``Pikachu``. The global cards collection reports
25,782 cards in English, so 16,941 of them is 65.7% — partial, and the
coverage attached to every local answer says so.

Nothing here sends anything: ``replay_client`` carries a transport that
raises on anything handed to it.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

import archive.tests.fixture_corpus as fixture_corpus
from scrydex_v1.cache import CoverageState
from scrydex_v1.pokemon import PokemonCard, PokemonExpansion
from scrydex_v1.resources import LocalResult

pytestmark = pytest.mark.anyio

CARDS = 16_941
EXPANSIONS = 226
CARDS_IN_ENGLISH = 25_782
RARE_HOLO = 1_435
PIKACHU = 139
# Entity upserts a full reindex performs: a row per record plus a row per
# expansion block the records carry, repeats included.
UPSERTS = 34_308


async def rows(client, table: str) -> int:
    counted, _ = await client.cache._run("test", f"SELECT COUNT(*) FROM {table}")
    return int(counted[0][0])


# --- Phase 11.3: the projection ---------------------------------------------


async def test_the_corpus_projects_into_one_row_per_record(replay_client) -> None:
    """The guard on everything below, and the proposal's own arithmetic.

    16,941 cards arrived inside 231 pages, and the 226 expansions among
    them arrived 75 times over — 5.53 MB of duplicated expansion JSON for
    73 KB of distinct expansions, stored here once each.
    """
    assert await rows(replay_client, "scrydex_pokemon_cards") == CARDS
    assert await rows(replay_client, "scrydex_pokemon_expansions") == EXPANSIONS


async def test_every_card_in_the_corpus_round_trips_field_for_field(
    replay_client, corpus
) -> None:
    """R5's guard: a lossy projection would lose data that was paid for.

    Asserted over every card the corpus holds rather than one, because the
    property that matters is that a reassembled record *is* the record —
    every field the API sent, including the ones no model declares, and the
    expansion block back in the place it was lifted out of.

    A card carried by two pages has one entity row, written by whichever
    page was stored last, so the comparison accepts any of the copies the
    corpus holds of that id.
    """
    sent: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for record in fixture_corpus.records("pokemon"):
        if isinstance(record, dict) and "supertype" in record and "expansion" in record:
            identity = (record["id"], str(record.get("language_code") or ""))
            sent.setdefault(identity, []).append(record)

    read, total = await replay_client.cache.entities(
        PokemonCard, filters={}, api_version="v1"
    )
    assert total == len(read) == CARDS

    for record in read:
        identity = (record["id"], str(record.get("language_code") or ""))
        copies = sent[identity]
        assert record in copies, identity


async def test_reindex_rebuilds_every_entity_row_from_the_records(
    replay_db, fake_transport
) -> None:
    """The repair, and the reason a seeded cache gains the index for free.

    Entity rows are derived, so they can always be dropped and rebuilt
    from the responses on disk — which is also how a database written
    before the projection existed gains one without spending a credit.
    """
    from archive.tests.conftest import SENTINEL
    from scrydex_v1 import Scrydex
    from scrydex_v1.cache import CacheConfig

    client = Scrydex(
        SENTINEL,
        "replay-team",
        plan="starter",
        cache=CacheConfig(path=replay_db),
        transport=fake_transport,
    )
    try:
        written = await client.cache.reindex()
        # Upserts rather than distinct rows: the write amplification the
        # proposal priced, which is a card and its expansion per record.
        assert written == UPSERTS
        assert await rows(client, "scrydex_pokemon_cards") == CARDS
        assert await rows(client, "scrydex_pokemon_expansions") == EXPANSIONS
        assert fake_transport.requests == []
    finally:
        await client.close()


# --- Phase 11.2: coverage ---------------------------------------------------


async def test_the_cards_collection_is_partial_and_says_by_how_much(
    replay_client,
) -> None:
    """The headline figure: 16,941 of the 25,782 the API reports in English.

    One page of the global cards collection was captured and 226 pages of
    expansion cards were, so the pages *seen* for this scope is 1 of 258 —
    and the records held is every card on disk, whichever page delivered
    it, because that is the question "how much of the catalogue do I have"
    actually asks.
    """
    found = await replay_client.cache.coverage(
        domain="pokemon", resource="cards", language="en", scope="all"
    )
    assert len(found) == 1
    coverage = found[0]
    assert coverage.state is CoverageState.PARTIAL
    assert coverage.total_count == CARDS_IN_ENGLISH
    assert coverage.records_held == CARDS
    assert coverage.pages_seen == 1 and coverage.pages_total == 258
    assert coverage.fraction == pytest.approx(CARDS / CARDS_IN_ENGLISH)


async def test_a_fully_walked_collection_is_complete(replay_client) -> None:
    """Three pages of expansions were captured and there are three."""
    found = await replay_client.cache.coverage(
        domain="pokemon", resource="expansions", language="en", scope="all"
    )
    assert found[0].state is CoverageState.COMPLETE
    assert found[0].complete is True
    assert found[0].records_held == found[0].total_count == EXPANSIONS
    assert found[0].pages_seen == found[0].pages_total == 3


async def test_an_expansion_scope_is_complete_when_its_one_page_is_held(
    replay_client,
) -> None:
    """``base2`` holds 64 cards, which is one page of a hundred."""
    found = await replay_client.cache.coverage(
        domain="pokemon",
        resource="cards",
        language="en",
        scope="expansion:base2",
    )
    assert found[0].state is CoverageState.COMPLETE
    assert found[0].total_count == 64
    # Narrower than ``all``, so there is no honest records_held to give:
    # the entity table knows a card is local, not which page brought it.
    assert found[0].records_held is None


async def test_an_expansion_nothing_was_captured_for_is_unknown(
    replay_client,
) -> None:
    """Asking about one scope always answers, and ``unknown`` is an answer."""
    found = await replay_client.cache.coverage(
        domain="pokemon", resource="cards", language="en", scope="expansion:zzz"
    )
    assert found[0].state is CoverageState.UNKNOWN
    assert found[0].pages_seen == 0 and found[0].fraction is None


async def test_every_captured_scope_has_a_coverage_row(replay_client) -> None:
    """228 scopes: the cards collection, the expansions collection, and the
    226 expansions whose cards were walked."""
    found = await replay_client.cache.coverage()
    assert len(found) == 228
    assert sum(1 for one in found if one.complete) == 94


# --- Phase 11.5: local filtering --------------------------------------------


async def test_a_local_filter_answers_from_the_index_with_coverage_attached(
    replay_client, fake_transport
) -> None:
    """The proposal's own example, and the number it measured.

    The coverage is the point as much as the rows are: 1,435 is every
    ``Rare Holo`` card *on disk*, the API holds more, and the result says
    so rather than presenting a partial answer as a whole one.
    """
    result = await replay_client.pokemon.cards.local(
        language="en", rarity="Rare Holo", sort="number", page_size=10
    )
    assert isinstance(result, LocalResult)
    assert result.total_count == RARE_HOLO
    assert result.count == 10 and result.total_pages == 144
    assert all(isinstance(card, PokemonCard) for card in result.data)
    assert all(card.rarity == "Rare Holo" for card in result.data)
    assert result.coverage.state is CoverageState.PARTIAL
    assert result.coverage.fraction == pytest.approx(CARDS / CARDS_IN_ENGLISH)
    assert fake_transport.requests == []


async def test_a_local_filter_on_a_name_uses_its_index(replay_client) -> None:
    result = await replay_client.pokemon.cards.local(
        language="en", name="Pikachu", page_size=5
    )
    assert result.total_count == PIKACHU
    assert {card.name for card in result.data} == {"Pikachu"}


async def test_local_paging_walks_the_matches_without_repeating_one(
    replay_client,
) -> None:
    first = await replay_client.pokemon.cards.local(
        language="en", rarity="Rare Holo", sort="id", page=1, page_size=50
    )
    second = await replay_client.pokemon.cards.local(
        language="en", rarity="Rare Holo", sort="id", page=2, page_size=50
    )
    assert len(first.data) == len(second.data) == 50
    assert not {card.id for card in first.data} & {card.id for card in second.data}


async def test_a_local_sort_is_a_sort(replay_client) -> None:
    ascending = await replay_client.pokemon.cards.local(
        language="en", name="Pikachu", sort="id", page_size=3
    )
    descending = await replay_client.pokemon.cards.local(
        language="en", name="Pikachu", sort="id", descending=True, page_size=3
    )
    identifiers = [card.id for card in ascending.data]
    assert identifiers == sorted(identifiers)
    assert identifiers[0] < [card.id for card in descending.data][0]


async def test_a_local_filter_on_an_undeclared_column_is_refused(
    replay_client,
) -> None:
    """``hp`` is a field of the model and not a column of the table.

    Refused rather than answered, for the reason ``_page_params`` refuses
    an unknown query parameter: the API ignores what it does not recognise
    and bills for the answer anyway, and nothing local should imitate that.
    """
    with pytest.raises(ValueError) as caught:
        await replay_client.pokemon.cards.local(language="en", hp="100")
    assert "hp" in str(caught.value)


async def test_a_resource_with_no_projection_has_no_local_query(
    replay_client,
) -> None:
    """Sealed products arrive one per request; the record key addresses them."""
    with pytest.raises(ValueError):
        await replay_client.pokemon.sealed.local()


async def test_a_local_filter_on_a_second_resource_does_the_same(
    replay_client,
) -> None:
    """Not a property of the cards resource: of ``Resource.local``."""
    result = await replay_client.pokemon.expansions.local(
        language="en", series="Base", page_size=100
    )
    assert result.total_count
    assert all(isinstance(one, PokemonExpansion) for one in result.data)
    assert result.coverage.state is CoverageState.COMPLETE


def test_no_local_result_can_be_built_without_its_coverage() -> None:
    """The rule the shape enforces rather than the documentation asking for it.

    ``coverage`` has no default, so there is no way to construct a result
    that carries rows and no state — and ``local()`` is the only method
    that returns local rows, so there is no path around it either.
    """
    coverage = [
        field for field in dataclasses.fields(LocalResult) if field.name == "coverage"
    ]
    assert coverage and coverage[0].default is dataclasses.MISSING
    with pytest.raises(TypeError):
        LocalResult(data=[], page=1, page_size=1, count=0, total_count=0)

    from scrydex_v1.resources import Resource

    assert Resource.local.__annotations__["return"] == "LocalResult[T]"
