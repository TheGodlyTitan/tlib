"""The database management surface: stats, prune, reindex, clear, vacuum.

Offline, and no key: a database is a file.

The load-bearing rule of the whole module is the one asserted first, and
it is the one that decides whether `prune` is a size reduction or data
loss:

    **A response body is prunable only when every record in it is
    already an entity row.**

`docs/proposals/v4/complete/003-bound-the-database-and-give-it-an-api.md`
wrote it down, and so does this file -- `docs/` is `.gitignore`d, so a
rule that lives only there is a rule that can disappear.

The second is the direction that *is* repairable: `reindex` rebuilds the
rows from the bodies for no credit. It is not the inverse of a prune --
a body a prune took is a body `reindex` no longer has -- so the tests
below hold both halves, the rebuild and the one-way cost.
"""
from __future__ import annotations
from datetime import datetime, timedelta
import asyncio
import json

import pytest
from pydantic import ValidationError

from scrydex import Scrydex, ScrydexConfig
from scrydex.api import StoredResponse
from scrydex.lib import TCG
from scrydex.storage import ScrydexStorage, manager

from support.payloads import FETCHED_AT, payload


CARD = payload("card")

# Every key the entity write path reads, and nothing else: it stores the
# payload as JSON and validates on the way out, so a rebuild needs no
# model -- which is what lets `StorageManager` live below the games.
MINIMAL = {
    "id":                   "GD06-001",
    "expansion_sort_order": 1,
    "expansion":            {"id": "GD06"},
}

CARDS_PATH = "/pokemon/v1/cards"
PARAMS     = "include=prices%2Cpop_reports"


@pytest.fixture
def storage(tmp_path):
    store = ScrydexStorage(tmp_path / "manage.db")
    yield store
    asyncio.run(store.close())


def page(*records: dict) -> str:
    """A collection body, as the API serves one."""
    return json.dumps({
        "page":        1,
        "page_size":   100,
        "count":       len(records),
        "total_count": len(records),
        "data":        list(records),
    })


def record(payload: dict) -> str:
    """A single-record body."""
    return json.dumps({"data": payload})


def stored(
    path: str = CARDS_PATH,
    body: str | None = None,
    *,
    params: str = PARAMS,
    age:    int = 0,
) -> StoredResponse:
    """One row of `scrydex_responses`, `age` seconds older than the rest."""
    return StoredResponse(
        request_key = f"{path}?{params}" if params else path,
        path        = path,
        params      = params,
        api_version = "v1",
        body        = body if body is not None else page(CARD),
        fetched_at  = datetime.fromisoformat(FETCHED_AT)
                      - timedelta(seconds=age),
    )


async def keep(storage: ScrydexStorage, *responses: StoredResponse) -> None:
    async with storage.transaction():
        for response in responses:
            await storage.responses.upsert(response)


async def rows(storage: ScrydexStorage, table: str) -> int:
    return await storage.count(f"SELECT count(*) FROM {table}")


# The rule: prunable means every record is already a row


async def test_a_body_whose_records_are_not_rows_is_not_prunable(storage):
    await keep(storage, stored())

    assert (await storage.manage.prune()).rows == 0
    assert (await storage.responses.totals())[0] == 1


async def test_a_body_whose_records_are_all_rows_is_prunable(storage):
    await keep(storage, stored())
    await storage.manage.reindex()

    assert (await storage.manage.prune()).rows == 1
    assert (await storage.responses.totals())[0] == 0


async def test_one_missing_record_protects_the_whole_body(storage):
    # The strict test, and the reason it is counted rather than sampled:
    # a page is prunable as a page or not at all, because the records it
    # holds that are not rows exist nowhere else.
    await keep(storage, stored(body=page(CARD, MINIMAL)))
    await storage.manage.reindex()
    async with storage.transaction():
        await storage.execute(
            "DELETE FROM scrydex_pokemon_cards WHERE id = ?", (CARD["id"],),
        )

    assert (await storage.manage.prune()).rows == 0


async def test_an_unroutable_body_is_never_pruned(storage):
    # The usage endpoint, and anything else this layer cannot account
    # for: no entity table, so no proof, so no deletion.
    await keep(storage, stored(path="/v1/usage", body=record({"id": "x"})))

    assert (await storage.manage.prune(responses="all")).rows == 0
    assert (await storage.responses.totals())[0] == 1


# prune


async def test_a_dry_run_reports_and_deletes_nothing(storage):
    await keep(storage, stored())
    await storage.manage.reindex()

    report = await storage.manage.prune(dry_run=True)

    assert report.rows == 1
    assert report.bytes == len(page(CARD))
    assert (await storage.responses.totals())[0] == 1
    # And the same call without it removes exactly what was reported.
    assert await storage.manage.prune() == report


async def test_a_single_record_body_survives_a_default_prune(storage):
    await keep(storage, stored(
        path=f"{CARDS_PATH}/{CARD["id"]}", body=record(CARD),
    ))
    await storage.manage.reindex()

    assert (await storage.manage.prune()).rows == 0
    assert (await storage.manage.prune(responses="all")).rows == 1


async def test_pruning_nothing_is_a_call_that_does_nothing(storage):
    await keep(storage, stored())
    await storage.manage.reindex()

    assert await storage.manage.prune(responses=False) == (
        await storage.manage.prune(dry_run=True, responses=False)
    )
    assert (await storage.responses.totals())[0] == 1


async def test_a_cap_prunes_the_oldest_until_the_rest_fit(storage):
    pages = [
        stored(params=f"page={number}", age=number)
        for number in (1, 2, 3)
    ]
    await keep(storage, *pages)
    await storage.manage.reindex()
    body = len(page(CARD))

    # Room for two of the three, so the oldest -- the highest `age` --
    # is the one that goes.
    report = await storage.manage.prune(max_bytes=body * 2)

    assert (report.rows, report.bytes) == (1, body)
    assert await storage.responses.get("/pokemon/v1/cards?page=3") is None
    assert await storage.responses.get("/pokemon/v1/cards?page=1")


async def test_a_window_boundary_does_not_change_what_a_prune_takes(
    storage, monkeypatch,
):
    # The predicate is asked of a window of the listing rather than a
    # row, so the one thing batching can get wrong is the seam between
    # two windows. Five pages across windows of two take the same
    # decision as five in one.
    monkeypatch.setattr(manager, "PRUNE_WINDOW", 2)
    pages = [stored(params=f"page={number}") for number in range(1, 6)]
    await keep(storage, *pages)
    await storage.manage.reindex()
    # One page's records are not rows, so that page -- and only that
    # page -- survives whichever window it lands in.
    async with storage.transaction():
        await storage.responses.upsert(
            stored(params="page=3", body=page(MINIMAL)),
        )

    report = await storage.manage.prune()

    assert report.rows == 4
    assert await storage.responses.get("/pokemon/v1/cards?page=3")


async def test_a_cap_stops_oldest_first_across_a_window_boundary(
    storage, monkeypatch,
):
    # The cap is read once per window and once per row, which is how a
    # `break` leaves both loops. Room for one of four, with the oldest
    # going first, means the three oldest go and the newest stays --
    # and the fourth window is never asked about.
    monkeypatch.setattr(manager, "PRUNE_WINDOW", 1)
    pages = [
        stored(params=f"page={number}", age=number)
        for number in (1, 2, 3, 4)
    ]
    await keep(storage, *pages)
    await storage.manage.reindex()
    body = len(page(CARD))

    report = await storage.manage.prune(max_bytes=body)

    assert (report.rows, report.bytes) == (3, body * 3)
    assert await storage.responses.get("/pokemon/v1/cards?page=1")


async def test_a_cap_leaves_the_file_over_it_rather_than_lose_a_record(
    storage,
):
    # Nothing is a row, so nothing is prunable, so a cap of zero removes
    # nothing at all. The cap is a ceiling on what may be reclaimed, not
    # a licence to delete the only copy of something.
    await keep(storage, stored())

    assert (await storage.manage.prune(max_bytes=0)).rows == 0
    assert (await storage.responses.totals())[0] == 1


# reindex


async def test_reindex_rebuilds_the_rows_from_the_bodies(storage):
    await keep(storage, stored(body=page(CARD, MINIMAL)))

    assert await storage.manage.reindex() == 2
    # A card carries its whole expansion, so the expansion row rides
    # along -- two cards, two expansions, one of each per card here.
    assert await rows(storage, "scrydex_pokemon_cards") == 2
    assert await rows(storage, "scrydex_pokemon_expansions") == 2


async def test_reindex_restores_a_table_that_was_emptied(storage):
    await keep(storage, stored())
    await storage.manage.reindex()
    async with storage.transaction():
        await storage.execute("DELETE FROM scrydex_pokemon_cards")

    assert await storage.manage.reindex() == 1
    assert await rows(storage, "scrydex_pokemon_cards") == 1


async def test_reindex_takes_one_tcg(storage):
    await keep(
        storage,
        stored(),
        stored(path="/gundam/v1/cards", body=page(MINIMAL)),
    )

    assert await storage.manage.reindex(TCG.GUNDAM) == 1
    assert await rows(storage, "scrydex_gundam_cards") == 1
    assert await rows(storage, "scrydex_pokemon_cards") == 0


async def test_reindex_skips_a_record_it_cannot_read_and_keeps_going(
    storage,
):
    # A body of a shape this release cannot account for stays where it
    # is, for the same reason a payload the models reject does: a later
    # release that can read it gets it for free.
    await keep(storage, stored(body=page({"id": "nothing-else"}, MINIMAL)))

    assert await storage.manage.reindex() == 1
    assert await rows(storage, "scrydex_pokemon_cards") == 1


async def test_a_single_record_body_reindexes(storage):
    await keep(storage, stored(
        path=f"{CARDS_PATH}/{CARD["id"]}", body=record(CARD),
    ))

    assert await storage.manage.reindex() == 1


async def test_an_expansion_collection_reindexes(storage):
    await keep(storage, stored(
        path="/pokemon/v1/expansions", body=page(CARD["expansion"]),
    ))

    assert await storage.manage.reindex() == 1
    assert await rows(storage, "scrydex_pokemon_expansions") == 1


async def test_reindex_writes_every_batch_and_the_remainder(storage):
    """
    `reindex` commits every `REINDEX_BATCH` responses rather than once
    per response, so the rebuild of a database larger than one batch
    runs across a boundary -- and a tail shorter than a batch is the
    half an off-by-one here would silently drop.

    The batch is shrunk rather than five hundred bodies written: what is
    being asserted is the boundary, and the boundary is the same at two.
    """
    await keep(storage, *(
        stored(params=f"page={number}", body=page({
            **MINIMAL, "id": f"GD06-{number:03d}",
        }), age=number)
        for number in range(5)
    ))

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(manager, "REINDEX_BATCH", 2)
        # Five cards and the one expansion they share.
        assert await storage.manage.reindex() == 5

    assert await rows(storage, "scrydex_pokemon_cards") == 5


async def test_the_listing_streams_and_carries_a_body_when_asked(storage):
    """
    Change 1 of 007: the listing is an async iterator, and `with_body`
    is what lets `reindex` read each body in the pass that found it
    rather than by a second primary-key lookup. `prune` and `stats` do
    not ask, and so still never read a body here.
    """
    await keep(storage, stored())

    listed = [row async for row in storage.responses.stored()]
    assert [row["request_key"] for row in listed] == [
        f"{CARDS_PATH}?{PARAMS}",
    ]
    assert "body" not in listed[0].keys()

    with_body = [
        row async for row in storage.responses.stored(with_body=True)
    ]
    assert json.loads(with_body[0]["body"])["data"][0]["id"] == CARD["id"]
    assert with_body[0]["bytes"] == len(with_body[0]["body"])


# stats and coverage


async def test_stats_say_where_the_size_is(storage):
    await keep(storage, stored())
    await storage.manage.reindex()

    info = await storage.manage.stats()

    assert info.path.endswith("manage.db")
    assert info.bytes > 0
    assert info.responses == (1, len(page(CARD)))
    assert info.entities["scrydex_pokemon_cards"][0] == 1
    # Only the tables holding something are reported, so six empty
    # games do not bury the one that costs.
    assert "scrydex_gundam_cards" not in info.entities


async def test_coverage_counts_the_rows_rather_than_trusting_a_flag(
    storage,
):
    await keep(storage, stored())
    await storage.manage.reindex()
    async with storage.transaction():
        await storage.coverage.upsert(
            CARDS_PATH, 2, datetime.fromisoformat(FETCHED_AT),
        )

    held, = await storage.manage.coverage()

    assert (held.tcg, held.resource, held.expansion_id) == (
        "pokemon", "cards", "",
    )
    assert (held.record_count, held.held) == (2, 1)
    assert not held.complete

    async with storage.transaction():
        await storage.coverage.upsert(
            CARDS_PATH, 1, datetime.fromisoformat(FETCHED_AT),
        )
    held, = await storage.manage.coverage()
    assert held.complete


async def test_coverage_of_an_expansion_scope_counts_that_expansion(
    storage,
):
    scope = f"/pokemon/v1/expansions/{CARD["expansion"]["id"]}/cards"
    await keep(storage, stored(path=scope))
    await storage.manage.reindex()
    async with storage.transaction():
        await storage.coverage.upsert(
            scope, 1, datetime.fromisoformat(FETCHED_AT),
        )

    held, = await storage.manage.coverage()

    assert held.held == 1
    assert held.complete


# clear and vacuum


async def test_clear_takes_one_tcg_and_leaves_the_others(storage):
    await keep(
        storage,
        stored(),
        stored(path="/gundam/v1/cards", body=page(MINIMAL)),
    )
    await storage.manage.reindex()
    async with storage.transaction():
        await storage.coverage.upsert(
            CARDS_PATH, 1, datetime.fromisoformat(FETCHED_AT),
        )

    await storage.manage.clear(tcg="pokemon")

    assert await rows(storage, "scrydex_pokemon_cards") == 0
    assert await rows(storage, "scrydex_gundam_cards") == 1
    assert await rows(storage, "scrydex_coverage") == 0
    assert (await storage.responses.totals())[0] == 1


async def test_clear_takes_everything_but_the_metadata(storage):
    await keep(storage, stored())
    await storage.manage.reindex()

    await storage.manage.clear()

    assert (await storage.responses.totals()) == (0, 0)
    assert (await storage.manage.stats()).entities == {}
    # Which SDK and API version wrote the file is not data: it is what
    # the next open reads to decide whether the file is readable at all.
    assert await rows(storage, "scrydex_metadata") == 1


async def test_vacuum_returns_the_bytes_it_reclaimed(storage):
    await keep(storage, *(
        stored(params=f"page={number}") for number in range(1, 20)
    ))
    await storage.manage.reindex()
    await storage.manage.prune()

    reclaimed = await storage.manage.vacuum()

    assert reclaimed > 0
    # And the database is still a database afterwards.
    assert await rows(storage, "scrydex_pokemon_cards") == 1


async def test_vacuum_on_a_database_with_nothing_to_reclaim(storage):
    await keep(storage, stored())

    assert await storage.manage.vacuum() == 0


# The cap, applied where it is applied


async def test_the_cap_is_applied_when_the_connection_opens(db_path):
    path   = db_path
    filled = ScrydexStorage(path)
    await keep(filled, stored())
    await filled.manage.reindex()
    await filled.close()

    capped = ScrydexStorage(path, max_response_bytes=0)
    try:
        assert (await capped.responses.totals()) == (0, 0)
        # The rows it was holding are what made the body prunable, and
        # they are still there.
        assert await rows(capped, "scrydex_pokemon_cards") == 1
    finally:
        await capped.close()


async def test_no_cap_is_the_default_and_deletes_nothing(db_path):
    path   = db_path
    filled = ScrydexStorage(path)
    await keep(filled, stored())
    await filled.manage.reindex()
    await filled.close()

    reopened = ScrydexStorage(path)
    try:
        assert (await reopened.responses.totals())[0] == 1
    finally:
        await reopened.close()


# The namespace, on a real client


@pytest.fixture
def client(db_path):
    built = Scrydex(ScrydexConfig(
        api_key = "not-a-key",
        team_id = "not-a-team",
        storage = {"db_path": db_path},
    ))
    yield built
    asyncio.run(built.close())


async def test_the_namespace_is_storage_and_not_cache(client):
    # `docs/_reference/clients.md` promised `client.cache.clear()` for as
    # long as no such attribute existed. 003 settled it the other way:
    # the layer is called storage everywhere else in the package, and
    # what it holds is data the account paid for, which is not what
    # "cache" tells a user deciding whether clearing is safe.
    assert client.storage is client._storage.manage
    assert not hasattr(client, "cache")

    for method in (
        "stats", "coverage", "prune", "reindex", "clear", "vacuum",
    ):
        assert callable(getattr(client.storage, method))

    # And the internals stay internal: the schema, the transactions and
    # the repositories are not reachable through the public name.
    for internal in ("execute", "transaction", "connection", "responses"):
        assert not hasattr(client.storage, internal)


async def test_a_client_with_no_cap_configured_has_none(client):
    assert client._storage._max_response_bytes is None


async def test_the_configured_cap_reaches_the_storage(db_path):
    built = Scrydex(ScrydexConfig(
        api_key = "not-a-key",
        team_id = "not-a-team",
        storage            = {
            "db_path": db_path, "max_response_bytes": 1024,
        },
    ))
    try:
        assert built._storage._max_response_bytes == 1024
    finally:
        await built.close()


def test_a_cap_below_zero_is_refused():
    with pytest.raises(ValidationError):
        ScrydexConfig(
            api_key = "not-a-key",
            team_id = "not-a-team",
            storage            = {
                "enabled": False, "max_response_bytes": -1,
            },
        )


# The dead tables that were dropped


@pytest.mark.parametrize("table", [
    "scrydex_domain_metadata",
    "scrydex_pokemon_card_price_history",
    "scrydex_pokemon_card_price_history_fetches",
])
async def test_a_fresh_database_declares_no_dead_table(storage, table):
    # Declared, indexed and read by nothing, so 003 dropped them. An
    # existing database keeps its own -- removing `CREATE TABLE IF NOT
    # EXISTS` leaves a table that is already there alone.
    assert await storage.count(
        "SELECT count(*) FROM sqlite_master WHERE name = ?", (table,),
    ) == 0


# Products, the third table a body can route to


PRODUCT = {
    "id":        "pokemon-sv1-booster",
    "expansion": {"id": "sv1"},
}

PRODUCTS_PATH = "/pokemon/v1/products"


async def test_a_product_body_is_rebuilt_into_its_table(storage):
    await keep(storage, stored(PRODUCTS_PATH, page(PRODUCT), params=""))

    assert await storage.manage.reindex() == 1
    assert await rows(storage, "scrydex_pokemon_products") == 1
    # A product carries its whole expansion, the way a card does.
    assert await rows(storage, "scrydex_pokemon_expansions") == 1


async def test_a_product_body_whose_records_are_rows_is_prunable(storage):
    await keep(storage, stored(PRODUCTS_PATH, page(PRODUCT), params=""))
    await storage.manage.reindex()

    assert (await storage.manage.prune()).rows == 1
    assert (await storage.responses.totals())[0] == 0


async def test_a_product_body_that_was_never_rebuilt_is_not_prunable(storage):
    await keep(storage, stored(PRODUCTS_PATH, page(PRODUCT), params=""))

    assert (await storage.manage.prune()).rows == 0
    assert (await storage.responses.totals())[0] == 1


async def test_one_piece_products_route_too(storage):
    await keep(
        storage, stored("/onepiece/v1/products", page(PRODUCT), params=""),
    )

    assert await storage.manage.reindex() == 1
    assert await rows(storage, "scrydex_one_piece_products") == 1


async def test_a_products_path_of_a_game_with_no_such_table_is_left_alone(
    storage,
):
    # `table_for` answers `None` rather than naming a table that was never
    # declared: the body stays, and nothing is asked about it.
    await keep(
        storage,
        stored("/magicthegathering/v1/products", page(PRODUCT), params=""),
    )

    assert await storage.manage.reindex() == 0
    assert (await storage.manage.prune()).rows == 0
    assert (await storage.responses.totals())[0] == 1
