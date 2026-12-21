"""Walking a game's cards, offline: the catalogue, and one expansion's.

The page walk is written once -- `CardsResource.get_all` and
`get_by_expansion` -- so it is asserted once here, over every game:
what a walk costs in requests, what it claims as coverage, and what a
second walk is served from. What a game does differently is a row in
`CASES`.

The payloads under ``payloads/`` are real recorded responses with their
``{"data": ...}`` envelope stripped. Nothing here reaches the network or
needs a key. One card is in test_cards.py, the expansions themselves in
test_expansions.py, and what a sync buys again in lib/test_sync.py.
"""
from __future__ import annotations

import asyncio

import pytest

from scrydex.storage import ScrydexStorage

from support.cases import CASES, Case, PAGE_SIZE, RECORDS, Wired, with_includes


def _ids(case: Case) -> str:
    return case.namespace.GAME.name.lower()


@pytest.fixture
def wired(request, db_path):
    storage = ScrydexStorage(db_path)
    yield Wired(request.param, storage)
    asyncio.run(storage.close())


def _over(cases: list[Case]):
    return pytest.mark.parametrize(
        "wired", cases, ids=[_ids(c) for c in cases], indirect=True,
    )


every_tcg = _over(CASES)


async def _walk(records, stop: int | None = None) -> list[str]:
    """The IDs an async iterator yields, abandoned after `stop` of them."""
    held: list[str] = []
    async for record in records:
        held.append(record.id)
        if len(held) == stop:
            break
    return held


# The card catalogue


@every_tcg
async def test_the_catalogue_is_paged_then_served_from_storage(wired):
    fetched = (await _walk(wired.cards_resource.get_all(limit=None)))
    assert fetched == wired.card_ids
    # 101 cards at 100 a page is two requests, so two credits.
    assert wired.paths == [wired.cards_path] * 2
    # Each page is keyed by its own parameters, so neither overwrote the other.
    for page in (1, 2):
        assert await wired.storage.responses.get(
            wired.page_key(wired.cards_path, page),
        ) is not None

    again = await wired.cards_resource.get_all(limit=None).__anext__()
    assert again.id in wired.card_ids
    assert len(wired.paths) == 2  # the second walk spent nothing


@every_tcg
async def test_a_complete_catalogue_is_served_from_the_records(wired):
    await _walk(wired.cards_resource.get_all(limit=None))
    async with wired.storage.transaction():
        await wired.storage.responses.delete_path(wired.cards_path)

    # The pages are gone, so the coverage row and the records are what
    # answer -- not the bodies they were written from.
    assert sorted(
        await _walk(wired.cards_resource.get_all(limit=None)),
    ) == sorted(wired.card_ids)
    assert len(wired.paths) == 2


@every_tcg
async def test_a_limited_walk_buys_whole_pages_and_yields_what_was_asked(wired):
    # Pages are bought whole: 10 cards asked for is still a page paid for,
    # and the other 90 are kept rather than thrown away.
    assert len((await _walk(wired.cards_resource.get_all(limit=10)))) == 10
    assert wired.paths == [wired.cards_path]
    assert await wired.repository.count_cards() == PAGE_SIZE


@every_tcg
async def test_a_limited_walk_does_not_claim_the_catalogue(wired):
    await _walk(wired.cards_resource.get_all(limit=10))
    assert not await wired.storage.coverage.is_complete(wired.cards_path, RECORDS)


@every_tcg
@pytest.mark.parametrize("limit", [0, -1])
async def test_a_card_limit_below_one_is_refused_before_it_costs_a_credit(
    wired, limit,
):
    with pytest.raises(ValueError, match="limit must be at least 1"):
        await _walk(wired.cards_resource.get_all(limit=limit))
    assert wired.paths == []


@every_tcg
async def test_an_abandoned_walk_does_not_pass_for_the_whole_catalogue(wired):
    assert (await
        _walk(wired.cards_resource.get_all(limit=None), stop=1)
    ) == wired.card_ids[:1]

    # The page that card came from is written, but no coverage row claims
    # the catalogue is complete, so the next walk still finishes it.
    assert await wired.repository.count_cards() == PAGE_SIZE
    assert not await wired.storage.coverage.is_complete(wired.cards_path, RECORDS)
    assert (await
        _walk(wired.cards_resource.get_all(limit=None))
    ) == wired.card_ids


@every_tcg
async def test_a_walk_wanting_pop_reports_replays_the_pages_a_plain_walk_paid(
    wired,
):
    # Every page carries `include`, so the two walks are the same requests
    # and the second one spends nothing.
    wired.http.collections[wired.cards_path] = [
        with_includes(record) for record in wired.cards
    ]
    await _walk(wired.cards_resource.get_all(limit=None))
    assert wired.paths == [wired.cards_path] * 2

    assert len(
        await _walk(
            wired.cards_resource.get_all(limit=None, pop_reports=True),
        ),
    ) == RECORDS
    assert len(wired.paths) == 2
    # And a complete walk claims the catalogue whatever it asked for.
    assert await wired.storage.coverage.is_complete(wired.cards_path, RECORDS)


@every_tcg
async def test_fetch_all_writes_every_record_and_every_body(wired):
    await _walk(wired.cards_resource.fetch_all())
    assert await wired.repository.count_cards() == RECORDS
    assert await wired.storage.responses.get(
        wired.page_key(wired.cards_path),
    ) is not None


@every_tcg
async def test_an_interrupted_walk_resumes_on_the_pages_it_paid_for(wired):
    await _walk(wired.cards_resource.fetch_all(), stop=1)
    # The first page is stored, so finishing the walk pays for the second
    # page only.
    assert (await
        _walk(wired.cards_resource.fetch_all(stored_ok=True))
    ) == wired.card_ids
    assert wired.paths == [wired.cards_path] * 2


# An expansion's cards


@every_tcg
async def test_expansion_cards_are_paged_then_served_from_storage(wired):
    fetched = (await
        wired.cards_resource.get_by_expansion(wired.expansion_id)
    )
    assert len(fetched) == RECORDS
    assert wired.paths == [wired.expansion_cards_path] * 2

    again = (await
        wired.cards_resource.get_by_expansion(wired.expansion_id)
    )
    assert sorted(c.id for c in again) == sorted(c.id for c in fetched)
    assert len(wired.paths) == 2  # the second call spent nothing


@every_tcg
async def test_a_held_expansion_is_served_from_the_records(wired):
    await wired.cards_resource.get_by_expansion(wired.expansion_id)
    async with wired.storage.transaction():
        await wired.storage.responses.delete_path(wired.expansion_cards_path)

    assert len(
        await wired.cards_resource.get_by_expansion(wired.expansion_id),
    ) == RECORDS
    assert len(wired.paths) == 2


@every_tcg
async def test_a_swept_expansion_is_not_the_whole_catalogue(wired):
    await wired.cards_resource.get_by_expansion(wired.expansion_id)
    # The rows are there, but they were bought under the expansion's
    # scope, so nothing claims the catalogue.
    assert not await wired.storage.coverage.is_complete(wired.cards_path, RECORDS)
    await _walk(wired.cards_resource.get_all(limit=None))
    assert len(wired.paths) == 4


@every_tcg
async def test_a_limited_expansion_walk_buys_one_page_and_claims_nothing(wired):
    fetched = (await
        wired.cards_resource.get_by_expansion(wired.expansion_id, limit=1)
    )
    assert len(fetched) == 1
    # Pages are bought whole, so one page paid for and 100 rows stored --
    # but a limited walk never completes the expansion, so storage may
    # not answer for it, and the next unlimited call pays again.
    assert wired.paths == [wired.expansion_cards_path]
    assert not await wired.storage.coverage.is_complete(
        wired.expansion_cards_path, RECORDS,
    )


@every_tcg
async def test_a_held_expansion_honours_the_limit(wired):
    await wired.cards_resource.get_by_expansion(wired.expansion_id)
    assert len(
        await wired.cards_resource.get_by_expansion(
            wired.expansion_id, limit=2,
        ),
    ) == 2
    assert len(wired.paths) == 2  # served from the records


@every_tcg
async def test_an_expansion_limit_below_one_is_rejected(wired):
    for call in (
        wired.cards_resource.get_by_expansion,
        wired.cards_resource.fetch_by_expansion,
    ):
        with pytest.raises(ValueError):
            await call(wired.expansion_id, limit=0)
    assert wired.paths == []  # and nothing was spent finding out


@every_tcg
async def test_fetch_by_expansion_writes_every_record(wired):
    cards = (await
        wired.cards_resource.fetch_by_expansion(wired.expansion_id)
    )
    assert await wired.repository.get_expansion_cards(wired.expansion_id) == cards
    assert await wired.storage.responses.get(
        wired.page_key(wired.expansion_cards_path),
    ) is not None
