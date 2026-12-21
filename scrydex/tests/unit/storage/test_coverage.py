"""Coverage: what a sweep may claim, and what makes it stop claiming it.

`scrydex_coverage` is keyed by game, resource and expansion rather than
by a collection's request path, so a caller holding an expansion ID can
ask about it directly. Two things follow and both are tested here:

* The cards and the sealed products of one expansion are separate rows.
  Under a single-column key they were the same row, and each sweep made
  the other's claim wrong.
* A collection's priced features are recorded rather than counted. The
  fixture card carries no prices at all -- which is what a card nobody
  has listed or graded looks like on any plan -- so counting the rows
  that carry them can never reach the set's size, and a
  `raw_prices=True` read would re-sweep for ever.

Offline throughout: the transport is `fakes.FakeHTTP` and no key is read.
"""
from __future__ import annotations
from datetime import (
    datetime,
    UTC,
)
import sqlite3
import asyncio

import pytest

from scrydex.pokemon import (
    PokemonNamespace,
    PokemonClient,
)
from scrydex.storage import ScrydexStorage
from scrydex.config import ScrydexConfig
from scrydex.events import parse_event
from scrydex.account import (
    Feature,
    Plan,
)
from scrydex.lib import TCG

from support.payloads import (
    payload,
    stamped,
)
from support.fakes import (
    fake_namespace,
    FakeHTTP,
)


CARD         = payload("card")
PRODUCT      = payload("product")
EXPANSION_ID = CARD["expansion"]["id"]

# One expansion holding both kinds of record, so the two sweeps collide
# on (tcg, expansion) and are told apart only by the resource.
CARDS_PATH     = f"/pokemon/v1/expansions/{EXPANSION_ID}/cards"
PRODUCTS_PATH  = f"/pokemon/v1/expansions/{EXPANSION_ID}/sealed"
CATALOGUE_PATH = "/pokemon/v1/cards"

CARDS = [{**CARD, "id": f"{EXPANSION_ID}-{n}"} for n in range(1, 4)]
PRODUCTS = [
    {**PRODUCT, "id": f"{EXPANSION_ID}-s{n}", "expansion": CARD["expansion"]}
    for n in range(1, 3)
]

COLLECTIONS = {
    CARDS_PATH:     CARDS,
    CATALOGUE_PATH: CARDS,
    PRODUCTS_PATH:  PRODUCTS,
}


@pytest.fixture
def storage(db_path):
    """Yield a temporary store and close it after use."""
    store = ScrydexStorage(db_path)
    yield store
    asyncio.run(store.close())


def wire(storage, plan: Plan = Plan.GROWTH):
    """Build a Pok?mon namespace over the fixture collections on one plan."""
    return fake_namespace(
        PokemonNamespace, storage, FakeHTTP(collections=COLLECTIONS), plan=plan,
    )


async def rows(storage) -> list[dict]:
    """Return coverage rows ordered by resource and expansion."""
    return [
        dict(row) for row in await storage.fetchall(
            "SELECT * FROM scrydex_coverage "
            "ORDER BY resource, expansion_id",
        )
    ]


# The key


async def test_a_sweep_is_keyed_by_tcg_resource_and_expansion(storage):
    """Check the coverage key and record count for an expansion sweep."""
    namespace = wire(storage)
    await namespace.get_expansion_cards(EXPANSION_ID)

    row, = await rows(storage)
    assert (row["tcg"], row["resource"], row["expansion_id"]) == (
        "pokemon", "cards", EXPANSION_ID,
    )
    assert row["record_count"] == len(CARDS)


async def test_the_catalogue_and_one_set_are_separate_rows(storage):
    """Check that catalogue and expansion sweeps retain separate coverage."""
    namespace = wire(storage)
    await namespace.get_expansion_cards(EXPANSION_ID)
    [card async for card in namespace.get_all_cards()]

    # The game-wide collection keys on no expansion, so the two sweeps
    # do not overwrite each other.
    assert [r["expansion_id"] for r in await rows(storage)] == [
        "", EXPANSION_ID,
    ]


async def test_cards_and_products_of_one_expansion_do_not_share_a_row(storage):
    """
    The defect a single-column key hid.

    Both sweeps are of the same expansion, and they hold different
    numbers of records. Keyed by expansion alone, whichever ran second
    would overwrite the other's count -- leaving one collection claiming
    a size it does not hold and the other re-fetched for ever.
    """
    namespace = wire(storage)
    http      = namespace._client._http

    await namespace.get_expansion_cards(EXPANSION_ID)
    await namespace.get_expansion_products(EXPANSION_ID)
    bought = len(http.paths)

    assert [
        (r["resource"], r["record_count"]) for r in await rows(storage)
    ] == [("cards", len(CARDS)), ("sealed", len(PRODUCTS))]

    # And each still answers for itself, so neither is bought again.
    await namespace.get_expansion_cards(EXPANSION_ID)
    await namespace.get_expansion_products(EXPANSION_ID)
    assert len(http.paths) == bought


# What a sweep claims


async def test_a_plain_sweep_claims_the_plan_so_a_priced_read_is_free(storage):
    """
    The second defect: features counted rather than recorded.

    Not one fixture card carries a price, so a count of the rows that do
    is zero however complete the set is. The sweep asked for nothing,
    but every request carries every ``include``, so what came back is
    what the plan reaches -- and that is what the row records.
    """
    namespace = wire(storage)
    http      = namespace._client._http

    await namespace.get_expansion_cards(EXPANSION_ID)
    bought = len(http.paths)
    assert bought  # the sweep happened

    held = await namespace.get_expansion_cards(
        EXPANSION_ID, raw_prices=True, graded_prices=True, pop_reports=True,
    )
    assert len(held) == len(CARDS)
    assert len(http.paths) == bought


async def test_a_starter_sweep_claims_only_what_its_plan_reaches(storage):
    """Check that the Starter plan records coverage for raw prices only."""
    # Starter reaches raw prices and neither of the other two, so a
    # sweep on it may vouch for one feature and not three.
    namespace = wire(storage, plan=Plan.STARTER)
    await namespace.get_expansion_cards(EXPANSION_ID)

    row, = await rows(storage)
    assert row["has_raw_prices"]
    assert not row["has_graded_prices"]
    assert not row["has_pop_reports"]


async def test_the_flags_accumulate_rather_than_replace(storage):
    """Check that later sweeps retain previously recorded feature flags."""
    # One request carries every `include`, so a later sweep asking for
    # less took nothing away. Overwriting would make two callers wanting
    # different features re-sweep in turn for ever.
    now = datetime.now(UTC)
    async with storage.transaction():
        await storage.coverage.upsert(
            CARDS_PATH, 3, now, features=(Feature.RAW_PRICES,),
        )
        await storage.coverage.upsert(
            CARDS_PATH, 3, now, features=(Feature.POP_REPORTS,),
        )

    assert await storage.coverage.is_complete(
        CARDS_PATH, 3, features=(Feature.RAW_PRICES, Feature.POP_REPORTS),
    )
    # And one never claimed is still not claimed.
    assert not await storage.coverage.is_complete(
        CARDS_PATH, 3, features=(Feature.GRADED_PRICES,),
    )


# What stops a claim


async def test_a_price_event_stops_a_collection_vouching_for_prices(storage):
    """
    The collection half of what a webhook invalidates.

    `CardRepository.mark_stale` clears the bit a single-card read
    filters on; this clears the flag a collection read asks instead of
    counting rows. Clearing one and not the other would leave the other
    serving what the event just said is wrong.
    """
    namespace = wire(storage)
    http      = namespace._client._http

    await namespace.get_expansion_cards(EXPANSION_ID, raw_prices=True)
    bought = len(http.paths)

    async with storage.transaction():
        touched = await storage.coverage.mark_stale(
            TCG.POKEMON, [EXPANSION_ID], features=(Feature.RAW_PRICES,),
        )
    assert touched == 1

    # The set is still held, so a read wanting no prices is still free.
    await namespace.get_expansion_cards(EXPANSION_ID)
    assert len(http.paths) == bought

    # The one wanting prices is not: the pages are replayed from storage
    # for no credit, and the row is written again.
    await namespace.get_expansion_cards(EXPANSION_ID, raw_prices=True)
    assert len(http.paths) == bought
    assert await storage.coverage.is_complete(
        CARDS_PATH, len(CARDS), features=(Feature.RAW_PRICES,),
    )


async def test_marking_stale_reaches_the_game_wide_collections_too(storage):
    """Check that an expansion invalidation clears catalogue coverage."""
    # A catalogue holds the cards of every expansion, so one changed
    # expansion is enough to stop it vouching for the feature.
    namespace = wire(storage)
    [card async for card in namespace.get_all_cards()]

    async with storage.transaction():
        assert await storage.coverage.mark_stale(
            TCG.POKEMON, ["some-other-expansion"],
            features=(Feature.RAW_PRICES,),
        ) == 1

    assert not await storage.coverage.is_complete(
        CATALOGUE_PATH, len(CARDS), features=(Feature.RAW_PRICES,),
    )


async def test_marking_stale_asks_nothing_for_nothing(storage):
    """Check that empty or unrelated invalidations leave coverage intact."""
    now = datetime.now(UTC)
    async with storage.transaction():
        await storage.coverage.upsert(
            CARDS_PATH, 3, now, features=(Feature.RAW_PRICES,),
        )

    async with storage.transaction():
        # Another game, no features named, and no expansions at all.
        assert await storage.coverage.mark_stale(
            TCG.MTG, [EXPANSION_ID], features=(Feature.RAW_PRICES,),
        ) == 0
        assert await storage.coverage.mark_stale(
            TCG.POKEMON, [EXPANSION_ID],
        ) == 0
        assert await storage.coverage.mark_stale(
            TCG.POKEMON, [], features=(Feature.RAW_PRICES,),
        ) == 0

    assert await storage.coverage.is_complete(
        CARDS_PATH, 3, features=(Feature.RAW_PRICES,),
    )


# The report


async def test_the_report_names_the_expansion_and_the_features(storage):
    """Check that the report includes the key, counts and covered features."""
    namespace = wire(storage)
    await namespace.get_expansion_cards(EXPANSION_ID)

    held, = await storage.manage.coverage()

    assert (held.tcg, held.resource, held.expansion_id) == (
        "pokemon", "cards", EXPANSION_ID,
    )
    assert (held.record_count, held.held) == (len(CARDS), len(CARDS))
    assert held.complete
    # The three the table has a column for, which Growth reaches all of.
    assert held.features == frozenset(
        {Feature.RAW_PRICES, Feature.GRADED_PRICES, Feature.POP_REPORTS},
    )


async def test_clear_takes_a_tcgs_coverage_by_its_column(storage):
    """Check that clearing one game preserves another game's coverage."""
    namespace = wire(storage)
    await namespace.get_expansion_cards(EXPANSION_ID)
    async with storage.transaction():
        await storage.coverage.upsert(
            "/magicthegathering/v1/cards", 1, datetime.now(UTC),
        )

    await storage.manage.clear(tcg="pokemon")

    assert [r["tcg"] for r in await rows(storage)] == [
        "magicthegathering",
    ]


# The replaced table


def test_a_request_path_coverage_table_is_replaced_on_open(tmp_path):
    """
    The one table the SDK drops rather than refuses.

    A coverage row is bookkeeping about the data and not the data: the
    bodies it was derived from are still stored, so the next sweep of a
    scope replays them for no credit and writes the row again.
    """
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.execute(
            "CREATE TABLE scrydex_coverage ("
            "  scope TEXT PRIMARY KEY, total_count INTEGER NOT NULL,"
            "  fetched_at TEXT NOT NULL) STRICT",
        )
        conn.execute(
            "INSERT INTO scrydex_coverage VALUES (?, ?, ?)",
            (CARDS_PATH, 3, "2026-01-02T03:04:05+00:00"),
        )

    store = ScrydexStorage(path)

    async def open_and_read():
        try:
            return {
                row["name"] for row in await store.fetchall(
                    "PRAGMA table_info(scrydex_coverage)",
                )
            }
        finally:
            await store.close()

    columns = asyncio.run(open_and_read())
    assert "scope" not in columns
    assert {"tcg", "resource", "expansion_id"} <= columns


def test_a_card_payload_the_suite_leans_on_carries_no_prices():
    """Check that fixture variants lack prices and population reports."""
    # The whole argument for recording the features rather than counting
    # the rows that carry them. If this ever starts carrying prices, the
    # tests above stop testing what they say they do.
    record = stamped(CARD)
    assert record["variants"]
    assert all(not v.get("prices") for v in record["variants"])
    assert all(v.get("pop_reports") is None for v in record["variants"])


# The client wires both halves


async def test_an_event_clears_the_row_bits_and_the_coverage_flag(db_path):
    """
    `BaseClient._mark_stale`, which has to clear both or neither.

    The row bits are what a single-card read filters on and the coverage
    flag is what a collection read asks instead of counting rows, so
    clearing one alone leaves the other serving what the event just said
    is wrong.
    """
    client = PokemonClient(
        ScrydexConfig(
            api_key = "k",
            team_id = "t",
            webhook = {"secret": "s"},
            storage = {"db_path": db_path},
        ),
    )
    store  = client._storage
    record = stamped(CARD)
    # A priced variant, so there is a bit to clear at all.
    record["variants"] = [
        {
            **record["variants"][0],
            "prices": [
                {
                    "condition": "NM", "grade": None, "company": None,
                    "is_perfect": False, "is_signed": False, "is_error": False,
                    "type": "raw", "currency": "USD", "market": 1.0,
                    "low": None, "trends": None,
                },
            ],
        },
    ]

    try:
        async with store.transaction():
            await client._cards._repository.upsert_card(record)
            await store.coverage.upsert(
                CARDS_PATH, 1, datetime.now(UTC),
                features=(Feature.RAW_PRICES, Feature.POP_REPORTS),
            )

        await client._mark_stale(
            parse_event(
                b'{"id": "evt_1",'
                b' "name": "pokemon.expansions.prices.raw_updated",'
                b' "data": {"expansion_ids": ["'
                + EXPANSION_ID.encode() + b'"]}}',
            ),
        )

        assert await client._cards._repository.get_card(
            record["id"], raw_prices=True,
        ) is None
        # Nor does the collection, and only for the feature named.
        assert not await store.coverage.is_complete(
            CARDS_PATH, 1, features=(Feature.RAW_PRICES,),
        )
        assert await store.coverage.is_complete(
            CARDS_PATH, 1, features=(Feature.POP_REPORTS,),
        )
    finally:
        await client.close()
