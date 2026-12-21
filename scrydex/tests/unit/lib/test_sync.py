"""What a sync buys again, over every game, offline.

`sync` can fetch a stored record again. A row younger than `max_age` is
skipped, an older one is bought, and one that was never stored is always
bought. Written once for every game, so it is asserted once here over
all six, cards and expansions alike. What a game does differently is a
row in `CASES`.

The payloads under ``payloads/`` are real recorded responses with their
``{"data": ...}`` envelope stripped. Nothing here reaches the network or
needs a key.
"""
from __future__ import annotations
from datetime import timedelta
import asyncio

import pytest

from scrydex.errors import StorageRequiredError
from scrydex.storage import ScrydexStorage

from support.cases import (
    RECORDS,
    CASES,
    Wired,
    Case,
)


DAY = timedelta(days=1)
"""A `max_age` nothing a test just stored is older than."""


NOTHING = timedelta(0)
"""A `max_age` nothing is younger than, so every sync under it buys."""


def _ids(case: Case) -> str:
    return case.namespace.GAME.name.lower()


@pytest.fixture
def wired(request, db_path):
    """Yield an offline game case backed by a temporary database."""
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


# Syncing


@every_tcg
async def test_a_second_get_answers_from_the_stored_row(wired):
    """Reuse a stored card on a repeated get."""
    await wired.cards_resource.get(wired.card_id)
    await wired.cards_resource.get(wired.card_id)
    assert wired.paths == [wired.card_path]


@every_tcg
async def test_a_card_sync_buys_the_card_again(wired):
    """Request the card again even when storage holds it."""
    await wired.cards_resource.get(wired.card_id)
    await wired.cards_resource.sync(entity_id=wired.card_id)
    # Neither the row nor the body behind it may answer a sync, so this
    # always costs a credit -- which is why it is its own call and not
    # something a `get` can be talked into.
    assert wired.paths == [wired.card_path] * 2


@every_tcg
async def test_a_card_sync_returns_one(wired):
    """Count one record for a successful single card sync."""
    # The count, not the card: `get_card` is what hands back an object.
    assert (await wired.cards_resource.sync(entity_id=wired.card_id)) == 1


@every_tcg
async def test_a_card_sync_overwrites_what_was_stored(wired):
    """Serve the refreshed card from storage after a sync."""
    await wired.cards_resource.get(wired.card_id)
    wired.http.bodies[wired.card_path] = {**wired.card, "name": "Renamed"}

    await wired.cards_resource.sync(entity_id=wired.card_id)
    # The row is what the sync brought back, not what it replaced, and
    # the `get` after it is free.
    assert (await wired.repository.get_card(wired.card_id)).name == "Renamed"
    bought = len(wired.paths)
    assert (await wired.cards_resource.get(wired.card_id)).name == "Renamed"
    assert len(wired.paths) == bought


@every_tcg
async def test_a_card_need_not_be_stored_to_be_synced(wired):
    """Store a previously unseen card by ID."""
    # A valid ID is all a sync needs: nothing is read first, so there is
    # no miss to fall through.
    await wired.cards_resource.sync(entity_id=wired.card_id)
    assert (await wired.repository.get_card(wired.card_id)).id == wired.card_id


@every_tcg
async def test_one_card_and_one_expansion_cannot_be_synced_together(wired):
    """Reject both scopes in one card sync before sending a request."""
    # Two scopes in one call would have to mean one of them silently
    # won. The two paths are different requests at different prices.
    with pytest.raises(ValueError, match="not both"):
        await wired.cards_resource.sync(
            entity_id=wired.card_id, expansion_id=wired.expansion_id,
        )
    assert wired.paths == []


@every_tcg
async def test_max_age_skips_a_card_younger_than_it(wired):
    """Return zero and skip requests for a fresh stored card."""
    await wired.cards_resource.get(wired.card_id)
    bought = len(wired.paths)
    assert (
        await wired.cards_resource.sync(entity_id=wired.card_id, max_age=DAY)
    ) == 0
    # The row was written a moment ago, so the credit is not spent.
    assert len(wired.paths) == bought


@every_tcg
async def test_max_age_buys_a_card_older_than_it(wired):
    """Request a stored card again when it exceeds the age limit."""
    await wired.cards_resource.get(wired.card_id)
    bought = len(wired.paths)
    # Nothing stored is younger than no time at all.
    await wired.cards_resource.sync(entity_id=wired.card_id, max_age=NOTHING)
    assert len(wired.paths) == bought + 1


@every_tcg
async def test_max_age_always_buys_a_card_that_is_not_stored(wired):
    """Fetch a missing card even when an age limit is set."""
    await wired.cards_resource.sync(entity_id=wired.card_id, max_age=DAY)
    # Never fetched and fetched too long ago are the same answer.
    assert wired.paths == [wired.card_path]


@every_tcg
async def test_a_sync_needs_a_database_to_write_to(wired):
    """Raise StorageRequiredError before requesting data without storage."""
    wired.namespace._client.config.storage.enabled = False
    for call in (
        lambda: wired.cards_resource.sync(entity_id=wired.card_id),
        lambda: wired.cards_resource.sync(expansion_id=wired.expansion_id),
        lambda: wired.cards_resource.sync(),
        lambda: wired.expansions_resource.sync(
            entity_id=wired.expansion_id,
        ),
        lambda: wired.expansions_resource.sync(),
    ):
        with pytest.raises(StorageRequiredError):
            await call()
    # And it refused before sending anything, so it cost nothing.
    assert wired.paths == []


@every_tcg
async def test_a_sync_overrules_a_complete_catalogue(wired):
    """Refetch and count all cards in a stored catalogue."""
    assert (await _walk(wired.cards_resource.get_all())) == wired.card_ids
    bought = len(wired.paths)
    # The coverage row says the catalogue is held; the sync buys it
    # anyway, and hands back the count rather than the cards.
    assert (await wired.cards_resource.sync()) == RECORDS
    assert len(wired.paths) == bought * 2


@every_tcg
async def test_max_age_skips_a_catalogue_swept_more_recently(wired):
    """Return zero and skip requests for a fresh card catalogue."""
    await _walk(wired.cards_resource.get_all())
    bought = len(wired.paths)
    assert (await wired.cards_resource.sync(max_age=DAY)) == 0
    assert len(wired.paths) == bought


@every_tcg
async def test_max_age_walks_a_catalogue_swept_longer_ago(wired):
    """Refetch and count cards when catalogue coverage is stale."""
    await _walk(wired.cards_resource.get_all())
    bought = len(wired.paths)
    assert (await wired.cards_resource.sync(max_age=NOTHING)) == RECORDS
    assert len(wired.paths) == bought * 2


@every_tcg
async def test_max_age_always_walks_a_catalogue_never_swept(wired):
    """Fetch and count cards when catalogue coverage is absent."""
    assert (await wired.cards_resource.sync(max_age=DAY)) == RECORDS


@every_tcg
async def test_a_sync_walks_a_held_set_again(wired):
    """Refetch and count cards in a previously fetched expansion."""
    await wired.cards_resource.get_by_expansion(wired.expansion_id)
    bought = len(wired.paths)
    written = await wired.cards_resource.sync(
        expansion_id=wired.expansion_id,
    )
    assert len(wired.paths) == bought * 2
    # The count is what a caller gets instead of the cards.
    assert written == RECORDS


@every_tcg
async def test_max_age_skips_a_set_swept_more_recently(wired):
    """Return zero and skip requests for fresh expansion card coverage."""
    await wired.cards_resource.get_by_expansion(wired.expansion_id)
    bought = len(wired.paths)
    written = await wired.cards_resource.sync(
        expansion_id=wired.expansion_id, max_age=DAY,
    )
    # Nothing bought is nothing written, and that is what 0 says.
    assert len(wired.paths) == bought
    assert written == 0


@every_tcg
async def test_max_age_walks_a_set_swept_longer_ago(wired):
    """Refetch and count cards when expansion coverage is stale."""
    await wired.cards_resource.get_by_expansion(wired.expansion_id)
    bought = len(wired.paths)
    written = await wired.cards_resource.sync(
        expansion_id=wired.expansion_id, max_age=NOTHING,
    )
    assert len(wired.paths) == bought * 2
    assert written == RECORDS


@every_tcg
async def test_max_age_always_walks_a_set_never_swept_whole(wired):
    """Fetch and count expansion cards when coverage is absent."""
    # No coverage row, so there is no sweep for `max_age` to be younger
    # than however generous it is.
    assert (
        await wired.cards_resource.sync(
            expansion_id=wired.expansion_id, max_age=DAY,
        )
    ) == RECORDS


@every_tcg
async def test_an_expansion_sync_buys_it_again(wired):
    """Refetch a stored expansion and count one refreshed record."""
    await wired.expansions_resource.get(wired.expansion_id)
    assert (
        await wired.expansions_resource.sync(entity_id=wired.expansion_id)
    ) == 1
    assert wired.paths.count(wired.expansion_path) == 2


@every_tcg
async def test_max_age_skips_an_expansion_younger_than_it(wired):
    """Return zero and skip requests for a fresh stored expansion."""
    await wired.expansions_resource.get(wired.expansion_id)
    bought = len(wired.paths)
    assert (
        await wired.expansions_resource.sync(
            entity_id=wired.expansion_id, max_age=DAY,
        )
    ) == 0
    assert len(wired.paths) == bought


@every_tcg
async def test_max_age_buys_an_expansion_older_than_it(wired):
    """Refetch a stored expansion when it exceeds the age limit."""
    await wired.expansions_resource.get(wired.expansion_id)
    bought = len(wired.paths)
    await wired.expansions_resource.sync(
        entity_id=wired.expansion_id, max_age=NOTHING,
    )
    assert len(wired.paths) == bought + 1


@every_tcg
async def test_a_sync_walks_the_expansions_again(wired):
    """Refetch and count all expansions in the stored catalogue."""
    await _walk(wired.expansions_resource.get_all())
    bought = len(wired.paths)
    assert (await wired.expansions_resource.sync()) == RECORDS
    assert len(wired.paths) == bought * 2


@every_tcg
async def test_max_age_skips_expansions_swept_more_recently(wired):
    """Return zero and skip requests for fresh expansion coverage."""
    await _walk(wired.expansions_resource.get_all())
    bought = len(wired.paths)
    assert (await wired.expansions_resource.sync(max_age=DAY)) == 0
    assert len(wired.paths) == bought


@every_tcg
async def test_max_age_walks_expansions_swept_longer_ago(wired):
    """Refetch and count expansions when catalogue coverage is stale."""
    await _walk(wired.expansions_resource.get_all())
    bought = len(wired.paths)
    assert (await wired.expansions_resource.sync(max_age=NOTHING)) == RECORDS
    assert len(wired.paths) == bought * 2
