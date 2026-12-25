"""Pruning, rebuilding and compacting.

A body may be pruned only if every record in it is held as a row.
"""
from __future__ import annotations
import asyncio
from pathlib import Path

import pytest

from scrydex.account import Feature
from scrydex.storage import (
    CardRepository,
    PruneReport,
    ScrydexStorage,
    manager,
)
from scrydex.storage.storage import API_VERSION

from support.payloads import payload, stamped
from support.prices import ROW_RAW_PRICE
from support.stored import body, keep


CARD  = payload("card")
CARDS = "/pokemon/v1/cards"

MINIMAL = {
    "id":                   "GD06-001",
    "expansion_sort_order": 1,
    "expansion":            {"id": "GD06"},
}
PRODUCT = {"id": "p1", "expansion": {"id": "sv1"}}


def pages(count: int) -> list:
    """Return `count` pages of one card each, oldest first."""
    return [
        body(CARDS, [{**MINIMAL, "id": f"c{page}"}], params=f"page={page}",
             days=page)
        for page in range(count)
    ]


async def rows(storage: ScrydexStorage, table: str) -> int:
    return await storage.scalar(f"SELECT count(*) FROM scrydex_{table}")


# ── Prune ────────────────────────────────────────────────────────────────────

async def test_a_page_is_pruned_only_once_all_its_records_are_rows(storage):
    await keep(storage, body(CARDS, [CARD, MINIMAL]))
    assert (await storage.manage.prune()).rows == 0

    await storage.manage.reindex()
    async with storage.transaction():
        await storage.execute(
            "DELETE FROM scrydex_pokemon_cards WHERE id = ?", (CARD["id"],),
        )
    assert (await storage.manage.prune()).rows == 0

    await storage.manage.reindex()
    assert (await storage.manage.prune()).rows == 1
    assert await storage.responses.totals() == (0, 0)


@pytest.mark.parametrize("data", [{"id": "x"}, None, "text", 3])
async def test_a_page_that_is_not_a_list_is_kept(storage, data):
    await keep(storage, body(CARDS, data))
    assert (await storage.manage.prune()).rows == 0


async def test_a_row_not_yet_committed_does_not_free_its_body(storage):
    await keep(storage, body(CARDS, [MINIMAL]))
    with pytest.raises(RuntimeError):
        async with storage.transaction():
            cards = CardRepository(storage.connection, "scrydex_pokemon")
            await cards.upsert(stamped(MINIMAL))
            pruning = asyncio.create_task(storage.manage.prune())
            await asyncio.sleep(0.05)
            raise RuntimeError
    assert (await pruning).rows == 0


async def test_a_page_newer_than_its_row_is_the_only_copy(storage):
    await keep(storage, body(CARDS, [MINIMAL]))
    await storage.manage.reindex()
    await keep(storage, body(CARDS, [MINIMAL], days=1))
    assert (await storage.manage.prune()).rows == 0


@pytest.mark.parametrize("path", [
    "/account/v1/usage",
    "/pokemon/v1/cards/x/listings",
    "/magicthegathering/v1/sealed",
    "/no-such-game/v1/cards",
])
async def test_a_body_without_a_table_is_left_alone(storage, path: str):
    await keep(storage, body(path, [PRODUCT]))
    assert await storage.manage.reindex() == 0
    assert (await storage.manage.prune(responses="all")).rows == 0
    assert (await storage.responses.totals())[0] == 1


async def test_a_single_record_needs_asking_for(storage):
    await keep(storage, body(f"{CARDS}/{CARD["id"]}", CARD))
    assert await storage.manage.reindex() == 1
    assert (await storage.manage.prune()).rows == 0
    assert (await storage.manage.prune(responses="all")).rows == 1


async def test_a_dry_run_reports_what_a_prune_would_delete(storage):
    await keep(storage, *pages(3))
    await storage.manage.reindex()

    assert await storage.manage.prune(responses=False) == PruneReport(0, 0)
    report = await storage.manage.prune(dry_run=True)
    assert (await storage.responses.totals())[0] == 3
    assert await storage.manage.prune() == report
    assert report.rows == 3


@pytest.mark.parametrize("window", [1, 2, 500])
async def test_a_cap_deletes_the_oldest_until_the_rest_fit(
    storage, monkeypatch: pytest.MonkeyPatch, window: int,
):
    monkeypatch.setattr(manager, "PRUNE_WINDOW", window)
    stored = pages(5)
    await keep(storage, *stored)
    await storage.manage.reindex()
    size = len(stored[0].body)

    assert (await storage.manage.prune(max_bytes=2 * size)).rows == 3
    for response in stored:
        kept = await storage.responses.get(response.request_key)
        assert (kept is not None) == (response in stored[3:])


async def test_sizes_are_bytes_and_not_characters(storage):
    # SDK-14
    response = body(CARDS, [{**MINIMAL, "name": "ポケモン"}])
    size     = len(response.body.encode())
    assert size > len(response.body)
    await keep(storage, response)
    await storage.manage.reindex()

    assert await storage.responses.totals() == (1, size)
    assert (await storage.manage.stats()).responses == (1, size)
    assert (await storage.manage.prune(max_bytes=size)).rows == 0
    assert await storage.manage.prune(max_bytes=size - 1) == (
        PruneReport(1, size)
    )


async def test_the_configured_cap_applies_on_opening(tmp_path: Path):
    path   = tmp_path / "test.db"
    filled = ScrydexStorage(path)
    await keep(filled, *pages(3))
    await filled.manage.reindex()
    await filled.close()

    for cap, left in ((None, 3), (0, 0)):
        storage = ScrydexStorage(path, max_response_bytes=cap)
        assert (await storage.responses.totals())[0] == left
        assert await rows(storage, "pokemon_cards") == 3
        await storage.close()


# ── Reindex ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("path", "table"),
    [
        (CARDS,                              "pokemon_cards"),
        # SDK-03
        ("/pokemon/v1/ja/cards",             "pokemon_cards"),
        ("/pokemon/v1/ja/expansions",        "pokemon_expansions"),
        ("/pokemon/v1/expansions/sv1/cards", "pokemon_cards"),
        # SDK-02
        ("/pokemon/v1/sealed",               "pokemon_products"),
        ("/pokemon/v1/expansions/sv1/sealed", "pokemon_products"),
        ("/onepiece/v1/sealed",              "one_piece_products"),
        ("/magicthegathering/v1/expansions", "mtg_expansions"),
    ],
)
async def test_every_kind_of_page_is_rebuilt_and_then_prunable(
    storage, path: str, table: str,
):
    await keep(storage, body(path, [MINIMAL]))
    assert await storage.manage.reindex() == 1
    assert await rows(storage, table) == 1
    assert (await storage.manage.prune()).rows == 1


async def test_reindex_can_take_one_game(storage):
    await keep(
        storage, body(CARDS, [MINIMAL]), body("/gundam/v1/cards", [MINIMAL]),
    )
    assert await storage.manage.reindex("gundam") == 1
    assert await rows(storage, "pokemon_cards") == 0
    with pytest.raises(ValueError):
        await storage.manage.reindex("chess")


async def test_reindex_skips_what_it_cannot_read(storage, caplog):
    unsortable = {**MINIMAL, "id": "x", "expansion_sort_order": None}
    await keep(storage, body(CARDS, [
        {"id": "no-expansion"}, "text", None, unsortable,
        {**MINIMAL, "id": "y", "variants": ["text"]}, MINIMAL,
    ]))
    assert await storage.manage.reindex() == 1
    assert caplog.text.count("cannot be stored") == 5
    assert (await storage.manage.prune()).rows == 0


async def test_reindex_writes_every_batch(
    storage, monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(manager, "REINDEX_BATCH", 2)
    await keep(storage, *pages(5))
    assert await storage.manage.reindex() == 5
    assert await rows(storage, "pokemon_cards") == 5


async def test_reindex_never_goes_back_in_time(storage):
    # SDK-12: the page is pruned, and an older single body is left.
    single = f"{CARDS}/{CARD["id"]}"
    await keep(
        storage,
        body(single, {**CARD, "name": "Old"}),
        body(CARDS, [{**CARD, "name": "New"}], days=30),
    )
    await storage.manage.reindex()
    await storage.manage.prune()
    assert await storage.manage.reindex() == 0
    assert await storage.scalar(
        "SELECT count(*) FROM scrydex_pokemon_cards "
        "WHERE json_extract(data, '$.name') = 'New'",
    ) == 1


async def test_reindex_keeps_stale_prices_stale(storage):
    # SDK-13
    variant = {**CARD["variants"][0], "prices": [ROW_RAW_PRICE]}
    await keep(storage, body(CARDS, [{**CARD, "variants": [variant]}]))
    await storage.manage.reindex()
    cards  = CardRepository(storage.connection, "scrydex_pokemon")
    prices = [Feature.RAW_PRICES]
    assert await cards.count(features=prices) == 1

    async with storage.transaction():
        await cards.mark_stale([CARD["expansion"]["id"]], prices)
    await storage.manage.reindex()
    assert await cards.count(features=prices) == 0


# ── Stats, Clear and Vacuum ──────────────────────────────────────────────────

async def test_stats_leave_out_empty_tables(storage):
    await keep(storage, *pages(2))
    await storage.manage.reindex()
    stats = await storage.manage.stats()

    assert {table: held[0] for table, held in stats.entities.items()} == {
        "scrydex_pokemon_cards": 2, "scrydex_pokemon_expansions": 1,
    }
    assert all(held[1] > 0 for held in stats.entities.values())
    assert stats.bytes == Path(stats.path).stat().st_size


async def test_clear_empties_everything_but_the_metadata(storage):
    await keep(storage, *pages(2), body("/onepiece/v1/cards", [MINIMAL]))
    await storage.manage.reindex()

    # Two bodies, two cards, one expansion.
    assert await storage.manage.clear(tcg="pokemon") == 5
    assert (await storage.responses.totals())[0] == 1
    assert await rows(storage, "one_piece_cards") == 1
    assert await storage.manage.clear() == 3
    assert (await storage.manage.stats()).entities == {}
    row = await storage.fetchone("SELECT * FROM scrydex_metadata")
    assert row["api_version"] == API_VERSION


async def test_vacuum_returns_the_bytes_the_file_lost(storage):
    assert await storage.manage.vacuum() == 0
    await keep(storage, body(CARDS, [{"id": "a", "text": "x" * 200_000}]))
    before = (await storage.manage.stats()).bytes
    await storage.manage.clear()

    saved = await storage.manage.vacuum()
    assert saved > 150_000
    assert (await storage.manage.stats()).bytes == before - saved
