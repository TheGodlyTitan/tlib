"""When a collection may be answered from storage alone."""
from __future__ import annotations

import pytest

from scrydex.account import Feature
from scrydex.lib import TCG
from scrydex.storage import ScrydexStorage
from scrydex.utils import utcnow

from support.payloads import payload
from support.stored import at, body, keep


ALL    = "/pokemon/v1/cards"
JA     = "/pokemon/v1/ja/cards"
SET    = "/pokemon/v1/expansions/me2/cards"
SEALED = "/pokemon/v1/expansions/me2/sealed"
RAW    = Feature.RAW_PRICES
POP    = Feature.POP_REPORTS


async def cover(
    storage: ScrydexStorage, scope: str, count: int = 3, *features: Feature,
) -> None:
    async with storage.transaction():
        await storage.coverage.upsert(scope, count, at(), features=features)


async def test_every_kind_of_collection_is_counted_apart(
    storage: ScrydexStorage,
):
    scopes = [ALL, JA, SET, SEALED]
    for count, scope in enumerate(scopes, start=1):
        await cover(storage, scope, count)

    for count, scope in enumerate(scopes, start=1):
        assert await storage.coverage.is_complete(scope, count)
        assert not await storage.coverage.is_complete(scope, count - 1)
    assert not await storage.coverage.is_complete("/pokemon/v1/en/cards", 99)


async def test_the_last_whole_read_is_what_counts(storage: ScrydexStorage):
    await cover(storage, SET, 9, RAW)
    await cover(storage, SET, 3, POP, Feature.GRADED_PRICES)

    held = [POP, Feature.GRADED_PRICES]
    assert await storage.coverage.is_complete(SET, 3, features=held)
    assert not await storage.coverage.is_complete(SET, 2, features=held)
    assert not await storage.coverage.is_complete(SET, 3, features=[RAW, POP])


async def test_a_local_database_is_always_complete(tmp_path):
    storage = ScrydexStorage(tmp_path / "test.db", local=True)
    assert await storage.coverage.is_complete(ALL, 0, features=[RAW])
    await storage.close()


async def test_freshness_is_the_age_of_the_last_whole_read(
    storage: ScrydexStorage,
):
    assert not await storage.coverage.is_fresh(ALL, float("inf"))
    await cover(storage, ALL)
    for age in (float("inf"), 1e11):
        assert await storage.coverage.is_fresh(ALL, age)
    assert not await storage.coverage.is_fresh(ALL, 60)
    async with storage.transaction():
        await storage.coverage.upsert(ALL, 3, utcnow())
    assert await storage.coverage.is_fresh(ALL, 60)


async def test_an_event_reaches_every_collection_holding_the_expansion(
    storage: ScrydexStorage,
):
    other = "/pokemon/v1/expansions/me1/cards"
    mtg   = "/magicthegathering/v1/cards"
    for scope in (ALL, JA, SET, other, mtg):
        await cover(storage, scope, 3, RAW, POP)

    async with storage.transaction():
        marked = await storage.coverage.mark_stale(TCG.POKEMON, ["me2"], [RAW])
        assert await storage.coverage.mark_stale(TCG.POKEMON, [], [RAW]) == 0
        assert await storage.coverage.mark_stale(TCG.POKEMON, ["me1"], []) == 0
    assert marked == 3

    for scope, held in {
        ALL: False, JA: False, SET: False, other: True, mtg: True,
    }.items():
        assert await storage.coverage.is_complete(
            scope, 3, features=[RAW],
        ) is held
        assert await storage.coverage.is_complete(scope, 3, features=[POP])


async def test_the_report_counts_the_rows_of_each_collection(
    storage: ScrydexStorage,
):
    english  = payload("card")
    japanese = {**english, "id": "ja-1", "language_code": "JA"}
    await keep(storage, body(ALL, [english, japanese]))
    await storage.manage.reindex()
    other = "/pokemon/v1/expansions/me1/cards"
    for scope in (ALL, JA, SET, other, SEALED, "/pokemon/v1/cards/x/listings"):
        await cover(storage, scope, 2, RAW)

    report = {
        (held.resource, held.expansion_id, held.language): held
        for held in await storage.manage.coverage()
    }
    assert {key: held.held for key, held in report.items()} == {
        ("cards", "", None):    2,
        ("cards", "", "ja"):    1,
        ("cards", "me2", None): 2,
        ("cards", "me1", None): 0,
        ("sealed", "me2", None): 0,
        ("listings", "x", None): None,
    }
    whole = report["cards", "", None]
    assert whole.complete
    assert whole.features == {RAW}
    assert whole.synced_at == at()
    assert not report["cards", "", "ja"].complete
    assert not report["listings", "x", None].complete


@pytest.mark.parametrize("tcg", ["pokemon", TCG.POKEMON])
async def test_clearing_one_game_keeps_the_others(
    storage: ScrydexStorage, tcg: str,
):
    await cover(storage, ALL)
    await cover(storage, "/onepiece/v1/cards")
    await storage.manage.clear(tcg=tcg)
    assert [held.tcg for held in await storage.manage.coverage()] == [
        "onepiece",
    ]
