"""The snapshot table, read and written directly.

Listings are the one entity the SDK does not store one row per. A row
here is a *snapshot* -- the top N listings of one card under one sort
order, replaced whole -- and what these tests hold to is the part of
that sentence the table itself has to enforce: one row per
`(card_id, sort)`, replaced and never merged, and read back stalest
first.

Offline, and no key: a database is a file.
"""
from __future__ import annotations
from datetime import datetime, timedelta, UTC
from uuid import uuid4
import asyncio

import pytest

from scrydex.pokemon import ListingSort, PokemonRepository
from scrydex.storage import ScrydexStorage


UPDATED_AT = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
"""Pinned rather than left to the clock, so a round trip is assertable."""

PARAMS = {"orderBy": "-sold_at", "page_size": 100, "n": 100}

CARD_ID = "me2-125"


def _listing(**overrides) -> dict:
    return {
        "id":         str(uuid4()),
        "source":     "ebay",
        "card_id":    CARD_ID,
        "title":      "Charizard ex PSA 10",
        "variant":    "holofoil",
        "company":    "PSA",
        "grade":      "10",
        "is_perfect": False,
        "is_error":   False,
        "is_signed":  False,
        "url":        "https://www.ebay.com/itm/1234567890",
        "price":      412.5,
        "currency":   "USD",
        "sold_at":    "2025/11/14",
        "fetched_at": "2026-01-02T03:04:05+00:00",
        **overrides,
    }


@pytest.fixture
def storage(db_path):
    store = ScrydexStorage(db_path)
    yield store
    asyncio.run(store.close())


@pytest.fixture
def repo(storage):
    return PokemonRepository(storage.connection)


async def _write(
    storage,
    repo,
    *,
    card_id:    str = CARD_ID,
    sort:       ListingSort = ListingSort.NEWEST,
    listings:   list[dict] | None = None,
    params:     dict | None = None,
    updated_at: datetime = UPDATED_AT,
) -> list[dict]:
    held = [_listing(card_id=card_id)] if listings is None else listings
    async with storage.transaction():
        await repo.upsert_snapshot(
            card_id, sort, params or PARAMS, held, updated_at,
        )
    return held


async def test_round_trip(storage, repo):
    written = await _write(storage, repo, listings=[_listing(), _listing()])

    snapshot = await repo.get_snapshot(CARD_ID, ListingSort.NEWEST)
    assert snapshot.card_id == CARD_ID
    assert snapshot.sort is ListingSort.NEWEST
    assert snapshot.params == PARAMS
    assert snapshot.updated_at == UPDATED_AT
    # Rank order, which is the order the API returned them in and the
    # only order a snapshot means anything in.
    assert [str(row.id) for row in snapshot.data] == [
        row["id"] for row in written
    ]


async def test_get_returns_none_when_absent(storage, repo):
    assert await repo.get_snapshot(CARD_ID, ListingSort.NEWEST) is None


async def test_each_sort_is_its_own_row(storage, repo):
    await _write(storage, repo, sort=ListingSort.NEWEST)
    await _write(
        storage, repo, sort=ListingSort.CHEAPEST, listings=[_listing()] * 1,
    )

    assert await repo.get_snapshot(CARD_ID, ListingSort.NEWEST) is not None
    assert await repo.get_snapshot(CARD_ID, ListingSort.CHEAPEST) is not None
    assert await repo.get_snapshot(CARD_ID, ListingSort.OLDEST) is None
    assert (await storage.fetchone(
        "SELECT count(*) c FROM scrydex_pokemon_listings",
    ))["c"] == 2


async def test_upsert_replaces_rather_than_merges(storage, repo):
    first  = await _write(storage, repo, listings=[_listing(), _listing()])
    second = await _write(storage, repo, listings=[_listing()])

    snapshot = await repo.get_snapshot(CARD_ID, ListingSort.NEWEST)
    # One listing where there were two, and not one of the first pair
    # survived: the row is the unit, not the listing.
    assert [str(row.id) for row in snapshot.data] == [second[0]["id"]]
    assert not (
        {str(row.id) for row in snapshot.data}
        & {row["id"] for row in first}
    )
    assert (await storage.fetchone(
        "SELECT count(*) c FROM scrydex_pokemon_listings",
    ))["c"] == 1


async def test_the_sort_column_refuses_a_value_outside_the_enum(storage, repo):
    # The `CHECK` is the schema saying what the enum says, so a row
    # written around the SDK cannot make `get_snapshot` fail to parse.
    with pytest.raises(Exception, match="CHECK constraint failed"):
        async with storage.transaction():
            await storage.execute(
                "INSERT INTO scrydex_pokemon_listings "
                "(card_id, sort, params, data, updated_at) "
                "VALUES (?, 'dearest', '{}', '[]', ?)",
                (CARD_ID, UPDATED_AT.isoformat()),
            )


# Selecting what to refresh


async def test_stale_snapshots_come_back_oldest_first(storage, repo):
    for sort, age in (
        (ListingSort.NEWEST,   timedelta(hours=1)),
        (ListingSort.CHEAPEST, timedelta(days=7)),
        (ListingSort.OLDEST,   timedelta(days=2)),
    ):
        await _write(
            storage, repo, sort=sort, updated_at=datetime.now(UTC) - age,
        )

    stale = await repo.stale_snapshots(limit=10)
    assert [s.sort for s in stale] == [
        ListingSort.CHEAPEST,  # a week old
        ListingSort.OLDEST,    # two days
        ListingSort.NEWEST,    # an hour
    ]


async def test_the_limit_caps_the_selection(storage, repo):
    for sort in ListingSort:
        await _write(storage, repo, sort=sort)
    # The budget guard: the spend is bounded in SQL, before the first
    # request is sent.
    assert len(await repo.stale_snapshots(limit=2)) == 2


async def test_max_age_excludes_a_snapshot_younger_than_it(storage, repo):
    await _write(
        storage, repo,
        sort=ListingSort.NEWEST,
        updated_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    await _write(
        storage, repo,
        sort=ListingSort.OLDEST,
        updated_at=datetime.now(UTC) - timedelta(days=3),
    )

    stale = await repo.stale_snapshots(max_age=3600.0, limit=10)
    assert [s.sort for s in stale] == [ListingSort.OLDEST]
    # And no `max_age` takes them whatever their age.
    assert len(await repo.stale_snapshots(limit=10)) == 2


async def test_a_card_id_narrows_the_selection(storage, repo):
    await _write(storage, repo, card_id=CARD_ID)
    await _write(storage, repo, card_id="me2-999")

    stale = await repo.stale_snapshots(card_id=CARD_ID, limit=10)
    assert [s.card_id for s in stale] == [CARD_ID]


async def test_stale_snapshots_carry_the_query_to_replay(storage, repo):
    params = {"orderBy": "price", "page_size": 50, "n": 50}
    await _write(storage, repo, sort=ListingSort.CHEAPEST, params=params)

    stale = await repo.stale_snapshots(limit=10)
    # The whole point of selecting rows rather than keys: a refresh
    # replays the query off the row.
    assert stale[0].params == params


async def test_nothing_stored_is_an_empty_selection(storage, repo):
    assert await repo.stale_snapshots(limit=10) == []
