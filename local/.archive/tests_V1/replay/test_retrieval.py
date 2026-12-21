"""Two more rows: a populated cache answers, and a walk reaches the end.

    | get() on a populated cache makes no request      | replay          |
    | Pagination walks a real collection               | replay, captured
                                                         once            |

Both run against ``fake_transport``, which raises if anything reaches it.
That is stronger than counting requests afterwards: the test cannot pass
having sent one, because sending one is the failure.

The corpus was captured with ``language=en``, so the collection calls name
it. The three promoted samples were captured before the language was a path
segment and carry none, so the record calls do not. Neither is a default
this file chose — it is what the entries say they were fetched as.
"""

from __future__ import annotations

import pytest

from scrydex_v1.models import PaginatedResponse
from scrydex_v1.pokemon import PokemonCard, PokemonExpansion, PokemonProduct

pytestmark = pytest.mark.anyio


async def test_the_replay_cache_holds_the_corpus(replay_client) -> None:
    """The guard on every other test here: an empty cache misses silently."""
    stats = await replay_client.cache.stats()
    assert stats["records"] == 232, stats


async def test_a_record_comes_out_of_the_cache_and_nothing_is_sent(
    replay_client, fake_transport
) -> None:
    """The row, in the shape testing.md writes it in."""
    card = await replay_client.pokemon.cards.get("me2-125", fallback=False)
    assert isinstance(card, PokemonCard)
    assert card.id == "me2-125"
    assert card.name == "Mega Charizard X ex"
    assert fake_transport.requests == []


async def test_a_second_resource_does_the_same(
    replay_client, fake_transport
) -> None:
    """Not a property of the cards resource: of ``Resource.get``."""
    product = await replay_client.pokemon.sealed.get("me1-s1", fallback=False)
    assert isinstance(product, PokemonProduct)
    assert fake_transport.requests == []


async def test_a_record_the_corpus_does_not_hold_is_a_miss_not_a_request(
    replay_client, fake_transport
) -> None:
    """``fallback=False`` returns ``None`` rather than paying to find out.

    The id has to be one no page holds either. ``sv1-1`` used to serve
    here and no longer can: it is in the corpus, inside the ``sv1``
    expansion page, and the entity rows now reach it — which is the point
    of the test below.
    """
    assert (
        await replay_client.pokemon.cards.get("zzz-999", fallback=False) is None
    )
    assert fake_transport.requests == []


async def test_a_card_that_arrived_in_a_page_is_served_without_a_request(
    replay_client, fake_transport
) -> None:
    """Phase 11.4, and the phase that pays for the whole upgrade.

    ``sv1-1`` was never requested on its own. It arrived inside
    ``expansions/sv1/cards`` page 1, so its record key — the one ``get()``
    builds — has never been written and never will be. Before the entity
    rows this returned ``None`` and a caller with the fallback on paid a
    credit for a card already on disk.
    """
    card = await replay_client.pokemon.cards.get("sv1-1", fallback=False)
    assert isinstance(card, PokemonCard)
    assert card.id == "sv1-1"
    # The record key is genuinely absent: this came out of the projection.
    assert await replay_client.cache.get("pokemon/v1/cards/sv1-1") is None
    assert fake_transport.requests == []


async def test_a_reassembled_card_carries_the_expansion_it_was_sent_with(
    replay_client, fake_transport
) -> None:
    """The reference is re-inlined, so one model and one validation path.

    The expansion block is stored once and pointed at from every card that
    was sent with it — 5.53 MB of duplicated expansions for 73 KB of
    distinct ones — and a card read back has it in place again.
    """
    card = await replay_client.pokemon.cards.get("sv1-1", fallback=False)
    assert card is not None and card.expansion is not None
    assert card.expansion.id == "sv1"
    assert card.expansion.name
    assert fake_transport.requests == []


async def test_a_cache_hit_is_counted_as_a_hit_and_not_as_a_request(
    replay_client, fake_transport
) -> None:
    before = replay_client._usage.tracker.cache_hits
    await replay_client.pokemon.cards.get("me2-125", fallback=False)
    assert replay_client._usage.tracker.cache_hits == before + 1
    assert replay_client._usage.tracker.requests == 0
    assert fake_transport.requests == []


# --- pagination ------------------------------------------------------------


async def test_one_page_comes_out_of_the_cache(
    replay_client, fake_transport
) -> None:
    page = await replay_client.pokemon.expansions.all(language="en")
    assert isinstance(page, PaginatedResponse)
    assert page.page == 1
    assert page.total_count == 226
    assert page.total_pages == 3
    assert len(page.data) == 100
    assert fake_transport.requests == []


async def test_the_walk_reaches_the_end_of_a_real_collection(
    replay_client, fake_transport
) -> None:
    """226 expansions over three captured pages, and not one request.

    The collection the corpus holds in full, which is what makes it the one
    the walk can be proven against: the cards collection is 25,782 records
    and page one is all anybody paid for.
    """
    seen = [
        expansion
        async for expansion in replay_client.pokemon.expansions.all(language="en")
    ]
    assert len(seen) == 226
    assert all(isinstance(expansion, PokemonExpansion) for expansion in seen)
    assert len({expansion.id for expansion in seen}) == 226
    assert fake_transport.requests == []


async def test_the_walk_stops_rather_than_asking_for_a_fourth_page(
    replay_client, fake_transport
) -> None:
    """The page that would cost a credit is the one after the last.

    Three pages of a hundred for 226 records means page three holds 26, and
    a walk that trusted ``count`` rather than ``total_pages`` would ask for
    a fourth. Nothing reaching the transport is the proof it did not.
    """
    page = await replay_client.pokemon.expansions.all(language="en", page=3)
    assert len(page.data) == 26
    assert page.page == page.total_pages == 3
    assert fake_transport.requests == []


async def test_a_sub_collection_page_is_its_own_entry(
    replay_client, fake_transport
) -> None:
    """``expansions/{id}/cards`` is cached under the path it was read at."""
    page = await replay_client.pokemon.cards.by_expansion("base1", language="en")
    assert page.page == 1
    assert all(isinstance(card, PokemonCard) for card in page.data)
    assert {card.expansion.id for card in page.data if card.expansion} == {"base1"}
    assert fake_transport.requests == []


async def test_the_cards_collection_page_one_is_what_was_paid_for(
    replay_client, fake_transport
) -> None:
    page = await replay_client.pokemon.cards.all(language="en")
    assert page.total_count == 25_782
    assert len(page.data) == 100
    assert fake_transport.requests == []
