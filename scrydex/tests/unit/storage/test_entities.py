"""One entity, one row: the JSON entity store.

Offline. Recorded payloads from ``payloads/`` through a temporary store.
The reduced schema preserves an exact round
trip, retains fields unknown to the SDK, and has no children to
order or cascade.
"""
from __future__ import annotations
import sqlite3
import asyncio
import json

import pytest

from scrydex.pokemon import (
    PokemonExpansion,
    PokemonProduct,
    PokemonCard,
)
from scrydex.errors import (
    ModelValidationError,
    StorageError,
)
from scrydex.storage import (
    ExpansionRepository,
    ProductRepository,
    CardRepository,
    ScrydexStorage,
)

from support.payloads import (
    FETCHED_AT,
    payload,
    stamped,
)
from support.prices import (
    ROW_GRADED_PRICE as GRADED_PRICE,
    ROW_RAW_PRICE as RAW_PRICE,
    POP_REPORT,
)


CARD      = payload("card")
EXPANSION = payload("expansion")
PRODUCT   = payload("product")

EXPANSION_ID = CARD["expansion"]["id"]

PREFIX = "scrydex_pokemon"
"""The prefix a resource composes for this game, which the repositories
take rather than declare."""


@pytest.fixture
def storage(db_path):
    """Yield a temporary store and close it after use."""
    store = ScrydexStorage(db_path)
    yield store
    asyncio.run(store.close())


@pytest.fixture
def repo(storage):
    """Return the card repository on the temporary store."""
    return CardRepository(storage.connection, PREFIX, PokemonCard)


@pytest.fixture
def expansions(storage):
    """Return the expansion repository on the temporary store."""
    return ExpansionRepository(storage.connection, PREFIX, PokemonExpansion)


@pytest.fixture
def products(storage):
    """Return the product repository on the temporary store."""
    return ProductRepository(storage.connection, PREFIX, PokemonProduct)


async def _upsert(storage, upsert, *records) -> None:
    """Write every record in one storage transaction."""
    async with storage.transaction():
        for record in records:
            await upsert(record)


def _card(id: str, **overrides) -> dict:
    """Return the recorded card with a new ID and field overrides."""
    return stamped(CARD, id=id, **overrides)


# The round trip


async def test_a_card_round_trips_whole(storage, repo):
    """Read a stored card as the complete validated model."""
    record = _card(CARD["id"])
    await _upsert(storage, repo.upsert_card, record)

    assert await repo.get_card(CARD["id"]) == (
        PokemonCard.model_validate(record)
    )


async def test_an_expansion_round_trips_whole(storage, expansions):
    """Read a stored expansion as the complete validated model."""
    record = stamped(EXPANSION)
    await _upsert(storage, expansions.upsert_expansion, record)

    assert await expansions.get_expansion(EXPANSION["id"]) == (
        PokemonExpansion.model_validate(record)
    )


async def test_a_product_round_trips_whole(storage, products):
    """Read a stored product as the complete validated model."""
    record = stamped(PRODUCT)
    await _upsert(storage, products.upsert_product, record)

    assert await products.get_product(PRODUCT["id"]) == (
        PokemonProduct.model_validate(record)
    )


async def test_get_returns_none_when_absent(
    storage, repo, expansions, products,
):
    """
    A row the table does not hold is `None`. The repository reports the
    absence; what it means -- pay the API, or give up -- is the client's.
    """
    assert await repo.get_card("no-such-card") is None
    assert await expansions.get_expansion("no-such-expansion") is None
    assert await products.get_product("no-such-product") is None


# The reason for the change


async def test_a_field_the_sdk_has_never_heard_of_survives_storage(storage, repo):
    """
    The whole point of the JSON column: the API grows a field, the SDK
    has no column and no model for it, and the payload is kept anyway.
    """
    record = _card(CARD["id"], holo_pattern="cosmos", quantity_printed=12345)
    await _upsert(storage, repo.upsert_card, record)

    stored = await storage.fetchone(
        "SELECT data FROM scrydex_pokemon_cards WHERE id = ?", (CARD["id"],),
    )

    data = json.loads(stored["data"])
    assert data["holo_pattern"] == "cosmos"
    assert data["quantity_printed"] == 12345
    # And the model, which has neither field, is unbothered by both.
    assert (await repo.get_card(CARD["id"])).id == CARD["id"]


async def test_a_card_is_one_row_plus_the_two_halves_that_move(storage, repo):
    """
    One row per card, and a row per variant for the two things that
    change on their own -- pop reports and prices. Nothing else is
    normalised out: no attack table, no legality table, and not the
    price-history pair, which was declared and indexed for a resource
    nobody has written and which 003 dropped --
    docs/proposals/v4/complete/003-bound-the-database-and-give-it-an-api.md.
    """
    await _upsert(storage, repo.upsert_card, _card(CARD["id"]))

    tables = [
        row["name"]
        for row in await storage.fetchall(
            # GLOB, not LIKE: LIKE reads `_` as a wildcard.
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name GLOB 'scrydex_pokemon_*' ORDER BY name",
        )
    ]

    assert tables == [
        "scrydex_pokemon_cards",
        "scrydex_pokemon_expansions",
        "scrydex_pokemon_listings",
        "scrydex_pokemon_pop_reports",
        "scrydex_pokemon_prices",
        "scrydex_pokemon_products",
    ]
    assert (await storage.fetchone(
        "SELECT count(*) c FROM scrydex_pokemon_cards",
    ))["c"] == 1
    # The recorded card carries neither, so neither table gets a row.
    assert await _rows(storage, "pop_reports") == 0
    assert await _rows(storage, "prices") == 0


async def test_the_expansion_a_card_carries_is_stored_too(
    storage, repo, expansions,
):
    """A card embeds its whole expansion, so the expansion row is free."""
    await _upsert(storage, repo.upsert_card, _card(CARD["id"]))

    expansion = await expansions.get_expansion(EXPANSION_ID)
    assert expansion is not None
    assert expansion.fetched_at.isoformat() == FETCHED_AT


async def test_a_product_also_stores_the_expansion_it_carries(
    storage, products, expansions,
):
    """Store the embedded expansion alongside the product."""
    await _upsert(storage, products.upsert_product, stamped(PRODUCT))

    assert await expansions.get_expansion(
        PRODUCT["expansion"]["id"],
    ) is not None


# Upsert, not insert


async def test_upsert_replaces_rather_than_accumulating(storage, repo):
    """Replace the existing row when writing the same card ID."""
    await _upsert(
        storage,
        repo.upsert_card,
        _card(CARD["id"], name="Before"),
        _card(CARD["id"], name="After"),
    )

    assert (await repo.get_card(CARD["id"])).name == "After"
    assert (await storage.fetchone(
        "SELECT count(*) c FROM scrydex_pokemon_cards",
    ))["c"] == 1


async def test_upsert_drops_a_field_the_newer_payload_no_longer_has(storage, repo):
    """
    No child rows means no stale ones. The row is the payload, so what the
    API stopped sending stops being stored.
    """
    await _upsert(
        storage,
        repo.upsert_card,
        _card(CARD["id"], rules=["Pokemon ex rule"]),
        _card(CARD["id"], rules=[]),
    )

    assert (await repo.get_card(CARD["id"])).rules == []


# Collections


async def test_cards_of_an_expansion_come_back_in_set_order(storage, repo):
    """Read cards in set order from either collection."""
    await _upsert(
        storage,
        repo.upsert_card,
        _card("x-3", expansion_sort_order=3),
        _card("x-1", expansion_sort_order=1),
        _card("x-2", expansion_sort_order=2),
    )

    held = await repo.get_expansion_cards(EXPANSION_ID)
    assert [c.id for c in held] == ["x-1", "x-2", "x-3"]
    assert [c async for c in repo.get_all_cards()] == held


async def test_get_by_expansion_ignores_other_expansions(storage, repo):
    """Return only cards from the requested expansion."""
    other = {**CARD["expansion"], "id": "other-expansion"}
    await _upsert(
        storage,
        repo.upsert_card,
        _card("x-1"),
        _card("y-1", expansion=other),
    )

    assert [c.id for c in await repo.get_expansion_cards("x")] == []
    assert [
        c.id for c in await repo.get_expansion_cards("other-expansion")
    ] == ["y-1"]


async def test_products_of_an_expansion_are_found_by_expansion(
    storage, products,
):
    """Return the stored product when reading its expansion."""
    await _upsert(storage, products.upsert_product, stamped(PRODUCT))

    held = await products.get_expansion_products(
        PRODUCT["expansion"]["id"],
    )
    assert [p.id for p in held] == [PRODUCT["id"]]


async def test_the_collections_are_empty_before_anything_is_stored(
    storage, repo, products,
):
    """Return empty card and product collections from an empty store."""
    assert [c async for c in repo.get_all_cards()] == []
    assert await repo.get_expansion_cards(EXPANSION_ID) == []
    assert await products.get_expansion_products(EXPANSION_ID) == []


# Two writers at once


async def test_a_rolled_back_write_does_not_take_a_concurrent_one_with_it(
    storage, repo,
):
    """
    One connection is one implicit SQLite transaction, so two
    overlapping `transaction()` blocks would share it and the rollback
    would discard the other writer's committed work.
    `ScrydexStorage._writing` is what stops them overlapping.
    """
    async def abandoned() -> None:
        async with storage.transaction():
            await repo.upsert_card(_card("doomed"))
            raise RuntimeError("abandoned half way")

    with pytest.raises(RuntimeError):
        await asyncio.gather(
            _upsert(storage, repo.upsert_card, _card("kept")),
            abandoned(),
        )

    assert await repo.get_card("kept") is not None
    assert await repo.get_card("doomed") is None


# Invalid stored payloads


async def test_a_stored_payload_the_models_reject_raises_the_sdk_error(storage, repo):
    """
    What an SDK upgrade that tightened a model would do to an older row:
    the SDK's own exception, carrying the payload, not pydantic's.
    """
    await _upsert(storage, repo.upsert_card, _card(CARD["id"]))
    await storage.execute(
        "UPDATE scrydex_pokemon_cards SET data = json_set(data, '$.variants', 1)",
    )

    with pytest.raises(ModelValidationError) as exc:
        await repo.get_card(CARD["id"])

    assert exc.value.model is PokemonCard


# The database an earlier release wrote


async def test_a_pre_json_database_is_refused_rather_than_half_upgraded(tmp_path):
    """
    `CREATE TABLE IF NOT EXISTS` would leave the old column-per-field
    table in place and fail on the first insert instead.

    The refusal is on the first query rather than in the constructor:
    opening an aiosqlite connection is an `await`, so `ScrydexStorage`
    opens on first use.
    """
    db   = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE scrydex_pokemon_cards (id TEXT PRIMARY KEY, name TEXT)",
    )
    conn.commit()
    conn.close()

    with pytest.raises(StorageError, match="no 'data' column"):
        await ScrydexStorage(db).connection()


# What a row carries


def _variants(card: dict, **fields) -> dict:
    """The card with every variant's `include` fields set to `fields`."""
    return {
        **card,
        "variants": [
            {
                **{k: v for k, v in variant.items() if k not in fields},
                **{k: v for k, v in fields.items() if v is not None},
            }
            for variant in card["variants"]
        ],
    }


async def _includes(storage, repo, card: dict) -> tuple[int, int, int]:
    """Store the card and return its three include bits."""
    await _upsert(storage, repo.upsert_card, stamped(card))
    row = await storage.fetchone(
        "SELECT includes_pop_report AS pop, includes_raw_prices AS raw, "
        "includes_graded_prices AS graded "
        "FROM scrydex_pokemon_cards WHERE id = ?",
        (card["id"],),
    )
    return row["pop"], row["raw"], row["graded"]


async def test_a_card_the_api_served_no_includes_for_carries_none(storage, repo):
    """Record zero include bits when no reports or prices are served."""
    assert await _includes(
        storage, repo, _variants(CARD, pop_reports=None, prices=[]),
    ) == (0, 0, 0)


async def test_an_empty_pop_report_is_still_a_pop_report_served(storage, repo):
    # The whole distinction the column exists for: a card nobody has
    # graded carries the key with nothing in it, and that is a plan that
    # has the feature -- not one that lacks it.
    """Record a present population report key with an empty list."""
    assert (await _includes(
        storage, repo, _variants(CARD, pop_reports=[], prices=[]),
    ))[0] == 1


async def test_raw_and_graded_prices_are_recorded_apart(storage, repo):
    # One `include` brings both, and a card may have raw prices and no
    # graded ones, so the two are counted separately.
    """Record raw and graded price availability in separate bits."""
    assert await _includes(
        storage, repo, _variants(CARD, pop_reports=None, prices=[RAW_PRICE]),
    ) == (0, 1, 0)
    assert await _includes(
        storage,
        repo,
        _variants(CARD, pop_reports=[], prices=[RAW_PRICE, GRADED_PRICE]),
    ) == (1, 1, 1)


async def test_a_read_passes_over_a_row_missing_what_was_asked_for(storage, repo):
    # A row that does not carry the include reads as absent, so the
    # caller falls through to the API rather than being handed a card
    # short of what it asked for.
    """Exclude a stored card from reads requiring an absent include."""
    await _upsert(
        storage,
        repo.upsert_card,
        stamped(_variants(CARD, pop_reports=None, prices=[])),
    )
    assert await repo.get_card(CARD["id"]) is not None
    assert await repo.get_card(CARD["id"], pop_reports=True) is None
    assert await repo.get_card(CARD["id"], raw_prices=True) is None
    assert await repo.count_cards() == 1
    assert await repo.count_cards(pop_reports=True) == 0
    assert await repo.get_expansion_cards(
        EXPANSION_ID, raw_prices=True,
    ) == []


async def test_a_row_that_carries_them_answers(storage, repo):
    """Return the stored card when it carries every required include."""
    await _upsert(
        storage,
        repo.upsert_card,
        stamped(_variants(CARD, pop_reports=[], prices=[RAW_PRICE])),
    )
    assert await repo.get_card(
        CARD["id"], pop_reports=True, raw_prices=True,
    ) is not None
    assert await repo.count_cards(pop_reports=True, raw_prices=True) == 1
    assert len(
        await repo.get_expansion_cards(EXPANSION_ID, raw_prices=True),
    ) == 1


async def test_the_includes_columns_are_added_to_a_database_without_them(db_path):
    """
    `CREATE TABLE IF NOT EXISTS` leaves an existing table alone, so a
    database written before cards carried their `include` fields has to
    have the columns added -- and its rows read as carrying nothing,
    which is what they are.

    The stamp is wound back with the columns, and that is the whole of
    what makes this a real old database rather than a mutilated current
    one. Since the ledger (`storage/migrations/`), a file already at
    `SCHEMA_VERSION` runs no step, so dropping the columns and leaving
    the stamp alone would describe a state no release can produce: the
    only way to lack these columns is to predate the migration that adds
    them, which is generation 4.
    """
    db    = db_path
    store = ScrydexStorage(db)
    for column in (
        "includes_pop_report",
        "includes_raw_prices",
        "includes_graded_prices",
    ):
        await store.execute(
            f"ALTER TABLE scrydex_pokemon_cards DROP COLUMN {column}",
        )
    await store.execute(
        "INSERT INTO scrydex_pokemon_cards "
        "(id, expansion_id, expansion_sort_order, data, fetched_at) "
        "VALUES ('old-1', ?, 1, '{}', ?)",
        (EXPANSION_ID, FETCHED_AT),
    )
    # The pragma is the ledger; the metadata row is only mirrored into.
    await store.execute("PRAGMA user_version = 3")
    await (await store.connection()).commit()
    await store.close()

    store = ScrydexStorage(db)
    repo  = CardRepository(store.connection, PREFIX, PokemonCard)
    assert await repo.count_cards() == 1
    assert await repo.count_cards(pop_reports=True, raw_prices=True) == 0
    # And the table takes a new row again, which is what the missing
    # columns would have failed on.
    await _upsert(
        store,
        repo.upsert_card,
        stamped(_variants(CARD, pop_reports=[], prices=[RAW_PRICE])),
    )
    assert await repo.count_cards(pop_reports=True, raw_prices=True) == 1
    await store.close()


# The two halves that move


VARIANT = CARD["variants"][0]["name"]


async def _rows(storage, table: str) -> int:
    return (await storage.fetchone(
        f"SELECT count(*) c FROM scrydex_pokemon_{table}",
    ))["c"]


def _dynamic(**fields) -> dict:
    """The recorded card with its one variant carrying `fields`."""
    return stamped(_variants(CARD, **fields))


BOTH = dict(pop_reports=[POP_REPORT], prices=[RAW_PRICE, GRADED_PRICE])


async def test_the_card_row_holds_no_prices_or_pop_reports(storage, repo):
    """What the split is for: `data` is the card, and not the market."""
    await _upsert(storage, repo.upsert_card, _dynamic(**BOTH))

    stored = json.loads(
        (await storage.fetchone(
            "SELECT data FROM scrydex_pokemon_cards WHERE id = ?",
            (CARD["id"],),
        ))["data"],
    )

    for variant in stored["variants"]:
        # Emptied, not removed: five of the six variant models require
        # `prices`, so the stored payload has to validate on its own.
        assert variant["pop_reports"] == []
        assert variant["prices"] == []
    # Every other field of the variant is untouched.
    assert stored["variants"][0]["name"] == VARIANT
    assert "images" in stored["variants"][0]


async def test_a_card_with_both_still_round_trips_whole(storage, repo):
    """Restore prices and population reports when reading the stored card."""
    record = _dynamic(**BOTH)
    await _upsert(storage, repo.upsert_card, record)

    assert await repo.get_card(CARD["id"]) == (
        PokemonCard.model_validate(record)
    )


async def test_each_half_is_a_row_of_its_own(storage, repo):
    """Store population rows by variant and price rows by variant and kind."""
    await _upsert(storage, repo.upsert_card, _dynamic(**BOTH))

    # One pop report row per variant; one price row per variant and
    # kind, because a card may carry raw prices and no graded ones.
    assert await _rows(storage, "pop_reports") == 1
    assert await _rows(storage, "prices") == 2
    rows = await storage.fetchall(
        "SELECT variant, kind FROM scrydex_pokemon_prices "
        "WHERE card_id = ? ORDER BY kind",
        (CARD["id"],),
    )
    assert [(r["variant"], r["kind"]) for r in rows] == [
        (VARIANT, "graded"), (VARIANT, "raw"),
    ]


async def test_either_half_is_readable_without_the_card(storage, repo):
    """Read prices and population reports independently by variant."""
    await _upsert(storage, repo.upsert_card, _dynamic(**BOTH))

    prices = await repo.get_prices(CARD["id"])
    assert [p.type for p in prices[VARIANT]] == ["raw", "graded"]
    assert [
        p.type for p in (await repo.get_prices(CARD["id"], kind="raw"))[VARIANT]
    ] == ["raw"]
    assert [
        p.type
        for p in (await repo.get_prices(CARD["id"], kind="graded"))[VARIANT]
    ] == ["graded"]

    reports = await repo.get_pop_reports(CARD["id"])
    assert [r.company for r in reports[VARIANT]] == ["PSA"]
    assert reports[VARIANT][0].total == 12


async def test_the_halves_read_empty_for_a_card_that_is_not_stored(
    storage, repo,
):
    """Return empty price and population mappings for an unknown card."""
    assert await repo.get_prices("nothing-1") == {}
    assert await repo.get_pop_reports("nothing-1") == {}


async def test_a_newer_payload_takes_away_the_rows_it_stopped_carrying(
    storage, repo,
):
    """
    The key is the variant, not the card, so the rows of a payload that
    stopped carrying one have to go -- or a read would put them back on
    a variant absent from the replacement payload.
    """
    await _upsert(
        storage,
        repo.upsert_card,
        _dynamic(**BOTH),
        _dynamic(pop_reports=[], prices=[RAW_PRICE]),
    )

    assert await _rows(storage, "pop_reports") == 0
    assert await _rows(storage, "prices") == 1

    card = await repo.get_card(CARD["id"])
    assert [p.type for p in card.variants[0].prices] == ["raw"]
    assert card.variants[0].pop_reports == []
    assert await repo.get_pop_reports(CARD["id"]) == {}


async def test_a_row_written_before_the_split_keeps_its_inline_data(
    storage, repo,
):
    """
    A database filled before the two tables existed holds both inside
    `data` and has no rows to put back. Such a row is served as it was
    stored rather than emptied; `reindex()` is what moves it across,
    for no credit.
    """
    legacy = _dynamic(pop_reports=[POP_REPORT], prices=[RAW_PRICE])
    await storage.execute(
        "INSERT INTO scrydex_pokemon_cards (id, expansion_id, "
        "expansion_sort_order, data, includes_pop_report, "
        "includes_raw_prices, includes_graded_prices, fetched_at) "
        "VALUES (?, ?, ?, ?, 1, 1, 0, ?)",
        (
            CARD["id"], EXPANSION_ID, legacy["expansion_sort_order"],
            json.dumps(legacy), FETCHED_AT,
        ),
    )
    await (await storage.connection()).commit()

    assert await _rows(storage, "prices") == 0
    card = await repo.get_card(CARD["id"])
    assert [p.type for p in card.variants[0].prices] == ["raw"]
    assert len(card.variants[0].pop_reports) == 1


async def test_the_halves_come_back_on_a_collection_read_too(storage, repo):
    """Restore prices and reports when reading card collections."""
    await _upsert(storage, repo.upsert_card, _dynamic(**BOTH))

    for card in await repo.get_expansion_cards(EXPANSION_ID):
        assert [p.type for p in card.variants[0].prices] == ["raw", "graded"]

    async for card in repo.get_all_cards():
        assert len(card.variants[0].pop_reports) == 1
