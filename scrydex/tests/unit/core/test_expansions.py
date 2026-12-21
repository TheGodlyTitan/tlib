"""Every game's expansions resource, offline: one, and the collection.

`ExpansionsResource` is written once and serves all six games, so it
is asserted once here over every one of them: what a second get is
served from, what a record answers without its stored body, and what a
sweep of the collection claims. What a game does differently is a row
in `CASES`.

The payloads under ``payloads/`` are real recorded responses with their
``{"data": ...}`` envelope stripped. Nothing here reaches the network or
needs a key. An expansion's cards are a walk, so they are in
test_collection.py.
"""
from __future__ import annotations

import asyncio

import pytest

from scrydex.storage import ScrydexStorage

from support.cases import CASES, Case, PAGE_SIZE, RECORDS, Wired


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


# One expansion


@every_tcg
async def test_an_expansion_is_served_from_storage_on_the_second_get(wired):
    expansion = (await
        wired.expansions_resource.get(wired.expansion_id)
    )
    model = wired.case.expansion_model
    assert isinstance(expansion, model)
    assert expansion.id == wired.expansion_id
    await wired.expansions_resource.get(wired.expansion_id)
    assert wired.paths == [wired.expansion_path]


@every_tcg
async def test_an_expansion_is_served_from_its_record_not_the_stored_response(wired):
    await wired.expansions_resource.get(wired.expansion_id)
    async with wired.storage.transaction():
        await wired.storage.responses.delete_path(wired.expansion_path)

    assert (await
        wired.expansions_resource.get(wired.expansion_id)
    ).id == wired.expansion_id
    assert wired.paths == [wired.expansion_path]


@every_tcg
async def test_an_expansion_fetch_ignores_a_stored_body_by_default(wired):
    await wired.expansions_resource.get(wired.expansion_id)
    await wired.expansions_resource.fetch(wired.expansion_id)
    assert wired.paths == [wired.expansion_path] * 2


@every_tcg
async def test_an_expansion_fetch_writes_the_record(wired):
    await wired.expansions_resource.fetch(wired.expansion_id)
    assert await wired.expansion_rows.get_expansion(wired.expansion_id) is not None
    assert await wired.storage.responses.get(wired.expansion_path) is not None


@every_tcg
async def test_the_expansion_a_card_carried_answers_get_for_free(wired):
    # Every card carries its whole expansion, so a card fetch fills the
    # expansion table -- which is what makes `get` prefer storage.
    await wired.cards_resource.get(wired.card_id)
    expansion = (await
        wired.expansions_resource.get(wired.expansion_id)
    )
    assert expansion.id == wired.expansion_id
    assert wired.paths == [wired.card_path]


# The expansion collection


@every_tcg
async def test_the_expansion_collection_is_paged_then_served_from_storage(wired):
    fetched = (await _walk(wired.expansions_resource.get_all()))
    assert fetched == wired.expansion_ids
    assert wired.paths == [wired.expansions_path] * 2

    again = (await _walk(wired.expansions_resource.get_all()))
    assert sorted(again) == sorted(fetched)
    assert len(wired.paths) == 2  # the second walk spent nothing


@every_tcg
async def test_a_complete_expansion_collection_is_served_from_the_records(wired):
    await _walk(wired.expansions_resource.get_all())
    async with wired.storage.transaction():
        await wired.storage.responses.delete_path(wired.expansions_path)

    assert sorted(
        await _walk(wired.expansions_resource.get_all()),
    ) == sorted(wired.expansion_ids)
    assert len(wired.paths) == 2


@every_tcg
async def test_an_abandoned_expansion_walk_does_not_pass_for_the_collection(wired):
    await _walk(wired.expansions_resource.get_all(), stop=1)
    assert not await wired.storage.coverage.is_complete(
        wired.expansions_path, RECORDS,
    )
    assert (await
        _walk(wired.expansions_resource.get_all())
    ) == wired.expansion_ids


@every_tcg
async def test_expansions_a_card_sweep_wrote_do_not_pass_for_the_collection(wired):
    # A card sweep writes every expansion it saw, and those rows carry no
    # coverage row -- which is what stops a well-stocked table from
    # passing for a complete one.
    await _walk(wired.cards_resource.get_all(limit=None))
    assert await wired.expansion_rows.get_all_expansions()
    assert not await wired.storage.coverage.is_complete(
        wired.expansions_path, RECORDS,
    )


@every_tcg
async def test_fetch_all_expansions_writes_every_record(wired):
    walked = (await _walk(wired.expansions_resource.fetch_all()))
    assert len(await wired.expansion_rows.get_all_expansions()) == len(walked)
    assert await wired.storage.responses.get(
        f"{wired.expansions_path}?page=1&page_size={PAGE_SIZE}",
    ) is not None


@every_tcg
def test_every_game_can_sweep_its_expansion_collection(wired):
    # The collection used to exist on four games and not on the other
    # two, because two of the six copied files were written without the
    # sweep. One generic resource is what makes that impossible -- see
    # docs/proposals/v4/complete/001-collapse-per-domain-copies.md. The path is
    # still unconfirmed on some games, and a game the API does not
    # serve it for raises `NotFoundError` at the cost of one credit.
    get_all   = wired.expansions_resource.get_all
    fetch_all = wired.expansions_resource.fetch_all
    assert callable(get_all)
    assert callable(fetch_all)
