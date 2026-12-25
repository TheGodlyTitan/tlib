"""Writing entities and reading them back."""
from __future__ import annotations
from typing import Any

import pytest

from scrydex import gundam, lorcana, mtg, one_piece, pokemon, riftbound
from scrydex.account import Feature
from scrydex.api import ScrydexResponse
from scrydex.errors import ModelValidationError
from scrydex.lib import TCG
from scrydex.storage import (
    CardRepository,
    ExpansionRepository,
    ProductRepository,
    ScrydexStorage,
)
from scrydex.storage.tables import table_prefix

from support.payloads import payload, stamped
from support.prices import (
    POP_REPORT,
    ROW_GRADED_PRICE as GRADED,
    ROW_RAW_PRICE as RAW,
)
from support.stored import at, body, write


CARD   = payload("card")
SET_ID = CARD["expansion"]["id"]
PREFIX = "scrydex_pokemon"

GAMES = {
    TCG.POKEMON:   ("card", pokemon.PokemonCard, pokemon.PokemonExpansion),
    TCG.LORCANA:   (
        "lorcana/card", lorcana.LorcanaCard, lorcana.LorcanaExpansion,
    ),
    TCG.RIFTBOUND: (
        "riftbound/card", riftbound.RiftboundCard, riftbound.RiftboundExpansion,
    ),
    TCG.GUNDAM:    ("gundam/card", gundam.GundamCard, gundam.GundamExpansion),
    TCG.ONE_PIECE: (
        "one_piece/card", one_piece.OnePieceCard, one_piece.OnePieceExpansion,
    ),
    TCG.MTG:       ("mtg/card", mtg.MTGCard, mtg.MTGExpansion),
}


@pytest.fixture
def cards(storage: ScrydexStorage) -> CardRepository[Any]:
    return CardRepository(storage.connection, PREFIX, pokemon.PokemonCard)


@pytest.fixture
def expansions(storage: ScrydexStorage) -> ExpansionRepository[Any]:
    return ExpansionRepository(
        storage.connection, PREFIX, pokemon.PokemonExpansion,
    )


def card(id: str = CARD["id"], *, days: float = 0, **changes: Any) -> dict:
    """Return the recorded card, changed, as fetched on a given day."""
    record    = stamped(CARD, id=id, **changes)
    stamp     = at(days).isoformat()
    expansion = {**record["expansion"], "fetched_at": stamp}
    return {**record, "fetched_at": stamp, "expansion": expansion}


def variant(name: str = "holofoil", **changes: Any) -> dict:
    """Return the recorded card's first variant under another name."""
    return {**CARD["variants"][0], "name": name, **changes}


# ── Every Game ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("tcg", TCG)
async def test_a_recorded_card_round_trips(storage: ScrydexStorage, tcg: TCG):
    name, card_model, expansion_model = GAMES[tcg]

    record = stamped(payload(name))
    prefix = table_prefix(tcg)
    cards  = CardRepository(storage.connection, prefix, card_model)

    expansions = ExpansionRepository(
        storage.connection, prefix, expansion_model,
    )
    await write(storage, cards.upsert, record)

    assert await cards.get(record["id"]) == card_model.model_validate(record)
    assert await expansions.get(record["expansion"]["id"]) == (
        expansion_model.model_validate(record["expansion"])
    )
    assert await cards.get("absent") is None
    assert await cards.count() == 1


@pytest.mark.parametrize(
    ("tcg", "name", "model"),
    [
        (TCG.POKEMON, "product", pokemon.PokemonProduct),
        (TCG.ONE_PIECE, "one_piece/product", one_piece.OnePieceProduct),
    ],
)
async def test_a_recorded_product_round_trips(
    storage: ScrydexStorage, tcg: TCG, name: str, model: Any,
):
    record   = stamped(payload(name))
    products = ProductRepository(
        storage.connection, table_prefix(tcg), model,
    )
    await write(storage, products.upsert, record)

    held = model.model_validate(record)
    assert await products.get(record["id"]) == held
    assert await products.in_expansion(record["expansion"]["id"]) == [held]
    assert await products.in_expansion("other") == []
    assert await storage.scalar(
        f"SELECT count(*) FROM {table_prefix(tcg)}_expansions",
    ) == 1


# ── Rows ─────────────────────────────────────────────────────────────────────

async def test_an_unknown_field_survives(storage, cards):
    await write(storage, cards.upsert, card(brand_new={"a": 1}))
    row = await storage.fetchone("SELECT * FROM scrydex_pokemon_cards")
    assert '"brand_new": {"a": 1}' in row["data"]


async def test_a_write_replaces_the_row(storage, cards):
    await write(storage, cards.upsert, card(brand_new=1, name="Old"))
    await write(storage, cards.upsert, card(name="New"))
    row = await storage.fetchone("SELECT * FROM scrydex_pokemon_cards")

    assert "brand_new" not in row["data"]
    assert await cards.count() == 1
    assert (await cards.get(CARD["id"])).name == "New"


async def test_reads_come_back_in_set_order(storage, cards, expansions):
    other = {**CARD["expansion"], "id": "aa1"}
    await write(
        storage, cards.upsert,
        card("c", expansion_sort_order=10),
        card("b", expansion_sort_order=9),
        card("a", expansion_sort_order=1, expansion=other),
    )
    assert [held.id async for held in cards.select()] == ["a", "b", "c"]
    assert [held.id for held in await cards.in_expansion(SET_ID)] == ["b", "c"]
    assert await cards.count() == 3
    assert await cards.count(SET_ID) == 2
    assert [held.id async for held in expansions.select()] == ["aa1", SET_ID]


async def test_a_fragment_narrows_a_read_and_binds_its_values(storage, cards):
    await write(storage, cards.upsert, card("a", name="x' OR 1"), card("b"))
    found = cards.select("json_extract(entity.data, '$.name') = ?", ("x' OR 1",))
    assert [held.id async for held in found] == ["a"]


async def test_a_row_the_model_rejects_raises(storage, cards):
    await write(storage, cards.upsert, card(name=None))
    with pytest.raises(ModelValidationError):
        await cards.get(CARD["id"])


async def test_an_expired_row_is_passed_over(storage, cards):
    fresh = CardRepository(
        storage.connection, PREFIX, pokemon.PokemonCard, ttl=60,
    )
    await write(storage, cards.upsert, card())

    assert await cards.get(CARD["id"]) is not None
    assert await fresh.get(CARD["id"]) is None
    assert await fresh.count() == 0
    assert [held async for held in fresh.select()] == []
    # A sync names its own age, whatever the TTL.
    assert await fresh.is_fresh(CARD["id"], float("inf"))
    assert not await fresh.is_fresh(CARD["id"], 60)


# ── Prices and Reports ───────────────────────────────────────────────────────

async def test_prices_and_reports_are_rows_of_their_own(storage, cards):
    record = card(variants=[
        variant("a", prices=[RAW, GRADED], pop_reports=[POP_REPORT]),
        variant("b", prices=[RAW], pop_reports=[]),
    ])
    await write(storage, cards.upsert, record)
    row = await storage.fetchone("SELECT data FROM scrydex_pokemon_cards")

    assert '"market"' not in row["data"]
    assert await cards.get(CARD["id"]) == (
        pokemon.PokemonCard.model_validate(record)
    )
    assert await cards.in_expansion(SET_ID) == [await cards.get(CARD["id"])]

    prices = await cards.get_prices(CARD["id"])
    assert {name: len(held) for name, held in prices.items()} == {
        "a": 2, "b": 1,
    }
    graded = await cards.get_prices(CARD["id"], kind="graded")
    assert [(name, len(held)) for name, held in graded.items()] == [("a", 1)]
    assert list(await cards.get_pop_reports(CARD["id"])) == ["a"]
    assert await cards.get_prices("absent") == {}
    assert await cards.get_pop_reports("absent") == {}


async def test_a_newer_card_takes_away_what_it_no_longer_carries(
    storage, cards,
):
    await write(storage, cards.upsert, card(variants=[
        variant("a", prices=[RAW, GRADED], pop_reports=[POP_REPORT]),
        variant("b", prices=[RAW]),
    ]))
    await write(storage, cards.upsert, card(variants=[
        variant("a", prices=[RAW], pop_reports=[]),
    ]))
    assert await cards.get_pop_reports(CARD["id"]) == {}
    prices = await cards.get_prices(CARD["id"])
    assert [(name, len(held)) for name, held in prices.items()] == [("a", 1)]


async def test_two_variants_of_one_name_keep_their_own_prices(storage, cards):
    # They cannot be told apart by name, so the card is stored whole.
    record = card(variants=[
        variant("a", prices=[RAW]), variant("a", prices=[GRADED]),
    ])
    await write(storage, cards.upsert, record)
    assert await cards.get(CARD["id"]) == (
        pokemon.PokemonCard.model_validate(record)
    )
    assert len((await cards.get_prices(CARD["id"]))["a"]) == 2


async def test_a_record_that_fails_half_way_leaves_the_old_one(
    storage, cards,
):
    good = {**CARD, "variants": [variant("a", prices=[RAW])]}
    bad  = {**good, "name": "Bad", "variants": [
        variant("a", prices=[RAW, {**GRADED, "type": None}]),
    ]}
    huge = {**good, "id": "huge", "expansion_sort_order": 2**70}
    for days, records in ((0, [good]), (1, [bad, huge, {**good, "id": "x"}])):
        answer = ScrydexResponse.from_stored(
            body("/pokemon/v1/cards", records, days=days),
        )
        async with storage.transaction():
            stored = await cards.store(answer)
    assert stored == {"x": True}
    held = await cards.get(CARD["id"], features=[Feature.RAW_PRICES])
    assert (held.name, held.fetched_at) == (CARD["name"], at())
    assert len((await cards.get_prices(CARD["id"]))["a"]) == 1


async def test_a_replayed_product_never_replaces_a_newer_one(storage):
    products = ProductRepository(
        storage.connection, "scrydex_pokemon", pokemon.PokemonProduct,
    )
    new = stamped(payload("product"), fetched_at=at(1).isoformat())
    old = {**new, "name": "Old", "fetched_at": at().isoformat()}
    await write(storage, products.upsert, new)
    await write(storage, products.upsert, old, replayed=True)
    assert (await products.get(new["id"])).name == new["name"]


async def test_a_selection_cannot_escape_the_lifetime(storage):
    cards = CardRepository(
        storage.connection, "scrydex_pokemon", pokemon.PokemonCard, ttl=60,
    )
    await write(storage, cards.upsert, card())
    assert [c async for c in cards.select("0 OR 1")] == []
    assert await cards.get_prices(CARD["id"]) == {}


@pytest.mark.parametrize(
    ("changes", "served"),
    [
        ({"prices": [], "pop_reports": None}, set()),
        # Served, and nobody has graded the card.
        ({"prices": [], "pop_reports": []}, {Feature.POP_REPORTS}),
        ({"prices": [RAW], "pop_reports": None}, {Feature.RAW_PRICES}),
        ({"prices": [GRADED], "pop_reports": None}, {Feature.GRADED_PRICES}),
    ],
)
async def test_a_read_passes_over_a_card_without_what_it_asks_for(
    storage, cards, changes: dict, served: set[Feature],
):
    await write(
        storage, cards.upsert, card(variants=[variant("a", **changes)]),
    )
    for feature in (
        Feature.RAW_PRICES, Feature.GRADED_PRICES, Feature.POP_REPORTS,
    ):
        held = await cards.get(CARD["id"], features=[feature])
        assert (held is not None) == (feature in served)
        assert await cards.count(features=[feature]) == (feature in served)
        assert len(
            await cards.in_expansion(SET_ID, features=[feature]),
        ) == (feature in served)


async def test_stale_data_stops_answering_and_the_card_does_not(
    storage, cards,
):
    priced = [variant("a", prices=[RAW, GRADED])]
    await write(storage, cards.upsert, card(variants=priced))
    async with storage.transaction():
        assert await cards.mark_stale([], [Feature.RAW_PRICES]) == 0
        assert await cards.mark_stale([SET_ID], []) == 0
        assert await cards.mark_stale(["other"], [Feature.RAW_PRICES]) == 0
        assert await cards.mark_stale([SET_ID], [Feature.RAW_PRICES]) == 1

    async def held(*features: Feature) -> bool:
        return await cards.get(CARD["id"], features=features) is not None

    assert await held()
    assert await held(Feature.GRADED_PRICES)
    assert not await held(Feature.RAW_PRICES)
    assert [
        price.type for price in (await cards.get_prices(CARD["id"]))["a"]
    ] == ["graded"]

    # The same body again is still the old price. A newer one is not.
    await write(
        storage, cards.upsert, card(variants=priced), replayed=True,
    )
    assert not await held(Feature.RAW_PRICES)
    await write(
        storage, cards.upsert, card(variants=priced, days=1), replayed=True,
    )
    assert await held(Feature.RAW_PRICES)


async def test_a_replayed_body_never_replaces_a_newer_row(
    storage, cards, expansions,
):
    new = [variant("a", prices=[RAW])]
    await write(
        storage, cards.upsert, card(name="New", variants=new, days=1),
    )
    old = card(name="Old", variants=[variant("a", prices=[GRADED])])
    old["expansion"]["name"] = "Old"
    await write(storage, cards.upsert, old, replayed=True)

    held = await cards.get(CARD["id"])
    assert held.name == "New"
    assert held.fetched_at == at(1)
    assert list((await cards.get_prices(CARD["id"], kind="graded"))) == []
    assert (await expansions.get(SET_ID)).name == CARD["expansion"]["name"]
