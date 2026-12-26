"""`LocalScrydex`: the database a `Scrydex` client filled, and nothing else."""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta

import pytest

from endpoint import Response
from endpoint.testing import AsyncMockTransport

from scrydex import (
    ConfigError,
    LibraryError,
    LocalOnlyError,
    LocalScrydex,
    NotFoundError,
    Scrydex,
    ScrydexConfig,
    StorageError,
    UnsupportedResourceError,
)
from scrydex.account import Feature
from scrydex.events import parse_event
from scrydex.query import Source

from support.deliveries import SECRET, delivery, sign
from support.games import GAMES, PRODUCT_GAMES
from support.payloads import payload

if TYPE_CHECKING:
    from support.games import Game


BY_NAME = {game.attribute: game for game in GAMES}
IMAGE   = "https://images.scrydex.com/pokemon/me1-1/large"


def named(game: Game) -> str:
    return game.attribute


@pytest.fixture
async def filled(open_client, api):
    """Store each game's records with a `Scrydex` client, then close it."""
    async with open_client(Scrydex) as client:
        for game in GAMES:
            namespace = getattr(client, game.attribute)
            await namespace.sync_catalog()
    api.requests.clear()
    api.usage_reads = 0


@pytest.fixture
async def open_local(api, db_path):
    """Open local clients with no credentials, and close them all."""
    opened: list[LocalScrydex] = []

    def open_local(transport=None, **config) -> LocalScrydex:
        config.setdefault("storage", {"db_path": db_path})
        opened.append(LocalScrydex(
            ScrydexConfig(**config), transport=transport or api.transport,
        ))
        return opened[-1]

    yield open_local
    for client in opened:
        await client.close()


@pytest.fixture
def local(filled, open_local) -> LocalScrydex:
    return open_local()


def sent_nothing(api) -> bool:
    return (api.requests, api.usage_reads, api.transport.calls) == ([], 0, [])


# ── What it serves ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("game", GAMES, ids=named)
async def test_every_games_records_are_read(game: Game, local, api):
    api.transport.reset()
    async with local:
        namespace = getattr(local, game.attribute)
        card      = await namespace.get_card(game.card["id"])
        expansion = await namespace.get_expansion(game.expansion["id"])
        cards     = [each async for each in namespace.get_all_cards()]
        within    = await namespace.get_expansion_cards(game.expansion["id"])
        sets      = [each async for each in namespace.get_all_expansions()]
    assert type(card) is game.card_model
    assert type(expansion) is game.expansion_model
    assert [each.id for each in cards + within] == [card.id] * 2
    assert [each.id for each in sets] == [expansion.id]
    assert sent_nothing(api)
    assert local.plan is None


@pytest.mark.parametrize("game", PRODUCT_GAMES, ids=named)
async def test_products_are_read_and_searched(game: Game, local, api):
    api.transport.reset()
    namespace = getattr(local, game.attribute)
    id        = game.sealed["id"]
    product   = await namespace.get_product(id)
    held      = [each async for each in namespace.get_all_products()]
    within    = await namespace.get_expansion_products(game.expansion["id"])
    results   = namespace.search_products(name=game.sealed["name"])
    found     = await results.to_list()
    assert type(product) is game.product_model
    assert [each.id for each in held + within + found] == [id] * 3
    assert results.source is Source.LOCAL
    assert sent_nothing(api)


@pytest.mark.parametrize("game", GAMES, ids=named)
@pytest.mark.parametrize("choice", [None, False, True])
async def test_every_search_uses_the_database(
    game: Game, local, api, choice: bool | None,
):
    api.transport.reset()
    namespace = getattr(local, game.attribute)
    cards     = namespace.search_cards(name=game.card["name"], local=choice)
    sets      = namespace.search_expansions(
        name=game.expansion["name"], local=choice,
    )
    assert [each.id for each in await cards.to_list()] == [game.card["id"]]
    assert [each.id for each in await sets.to_list()] == [
        game.expansion["id"],
    ]
    assert (cards.source, sets.source) == (Source.LOCAL, Source.LOCAL)
    assert sent_nothing(api)


@pytest.mark.parametrize("game", GAMES, ids=named)
async def test_a_record_not_held_is_not_found(game: Game, local, api):
    api.transport.reset()
    namespace = getattr(local, game.attribute)
    for call, kind in (
        (namespace.get_card, "cards"),
        (namespace.get_expansion, "expansions"),
    ):
        with pytest.raises(NotFoundError) as missing:
            await call("nothing")
        assert (missing.value.tcg, missing.value.resource) == (
            game.segment, kind,
        )
    assert await namespace.get_expansion_cards("nothing") == []
    assert sent_nothing(api)


async def test_a_row_marked_stale_is_still_read(
    filled, open_client, open_local, api,
):
    game = BY_NAME["lorcana"]
    async with open_client(Scrydex) as online:
        await online.dispatch(parse_event(delivery(
            "lorcana.expansions.prices.raw_updated", game.expansion["id"],
        )))
    api.transport.reset()
    local = open_local()

    card  = await local.lorcana.get_card(game.card["id"])
    cards = [
        each async for each in local.lorcana.get_all_cards(raw_prices=True)
    ]

    assert [each.id for each in cards] == [card.id]
    # One card asked for with what changed is not held up to date in it.
    with pytest.raises(NotFoundError):
        await local.lorcana.get_card(card.id, raw_prices=True)
    assert sent_nothing(api)


async def test_an_expired_row_is_a_miss(filled, open_local, db_path, api):
    api.transport.reset()
    game  = BY_NAME["gundam"]
    local = open_local(storage={"db_path": db_path, "entity_ttl": 1e-6})

    with pytest.raises(NotFoundError):
        await local.gundam.get_card(game.card["id"])
    assert [each async for each in local.gundam.get_all_cards()] == []
    assert await local.gundam.search_cards(name="Base").to_list() == []
    assert sent_nothing(api)


async def test_an_old_stored_answer_does_not_expire_a_row(
    filled, open_local, db_path,
):
    game  = BY_NAME["gundam"]
    local = open_local(storage={"db_path": db_path, "endpoint_ttl": 1e-6})
    assert (await local.gundam.get_card(game.card["id"])).id


# ── What it refuses ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("game", GAMES, ids=named)
async def test_every_sync_is_refused(game: Game, local, api):
    api.transport.reset()
    namespace = getattr(local, game.attribute)
    within    = game.expansion["id"]
    calls     = [
        lambda: namespace.sync_cards(),
        lambda: namespace.sync_cards(card_id=game.card["id"]),
        lambda: namespace.sync_cards(expansion_id=within),
        lambda: namespace.sync_cards(card_id="x", max_age=timedelta(0)),
        lambda: namespace.sync_expansions(),
        lambda: namespace.sync_expansions(expansion_id=within),
        lambda: namespace.sync_catalog(),
    ]
    if game.product is not None:
        calls += [
            lambda: namespace.sync_products(),
            lambda: namespace.sync_products(product_id=game.sealed["id"]),
            lambda: namespace.sync_products(expansion_id=within),
        ]
    for call in calls:
        with pytest.raises(LocalOnlyError):
            await call()
    assert sent_nothing(api)


async def test_listings_cannot_be_bought(local, api):
    api.transport.reset()
    card_id = BY_NAME["pokemon"].card["id"]
    with pytest.raises(LocalOnlyError):
        await local.pokemon.discover_listings(card_id)
    assert await local.pokemon.get_listings(card_id) is None
    assert await local.pokemon.refresh_listings() == 0
    assert sent_nothing(api)


async def test_a_stored_listing_is_read_and_cannot_be_refreshed(
    filled, open_client, open_local, api, monkeypatch,
):
    card_id = BY_NAME["pokemon"].card["id"]
    bought  = api.transport.fallback
    listing = payload("listing")
    page    = {"data": [listing], "page": 1, "page_size": 100, "count": 1}
    monkeypatch.setattr(
        api.transport, "fallback",
        lambda request: api._answer(request, 200, page | {"total_count": 1})
        if "/listings" in str(request.url) else bought(request),
    )
    async with open_client(Scrydex) as online:
        await online.pokemon.discover_listings(card_id)
    api.requests.clear()
    api.usage_reads = 0
    api.transport.reset()

    local = open_local()
    held  = await local.pokemon.get_listings(card_id)
    assert [str(each.id) for each in held.data] == [listing["id"]]
    with pytest.raises(LocalOnlyError):
        await local.pokemon.refresh_listings(max_age=timedelta(0))
    assert await local.pokemon.get_listings(card_id) == held
    assert sent_nothing(api)


def test_run_is_refused(filled, open_local, api, monkeypatch):
    api.transport.reset()
    monkeypatch.setattr(
        "scrydex.clients.base_client.setup_logging", lambda *a, **k: None,
    )
    with pytest.raises(LocalOnlyError):
        open_local().run()
    assert sent_nothing(api)


async def test_events_webhooks_and_the_account_are_refused(
    filled, open_local, api,
):
    api.transport.reset()
    local = open_local(webhook={"secret": SECRET})
    body  = delivery()

    async def handler(event) -> None:
        pass

    with pytest.raises(LocalOnlyError):
        local.event("on_event")(handler)
    with pytest.raises(LocalOnlyError):
        local.parse(body, sign(body))
    for call in (
        lambda: local.dispatch(parse_event(body)),
        local.start,
        local.account.get_usage,
        local.account.resolve_plan,
    ):
        with pytest.raises(LocalOnlyError):
            await call()
    # A refused `start` leaves the client open.
    assert await local.pokemon.get_card(BY_NAME["pokemon"].card["id"])
    assert sent_nothing(api)


@pytest.mark.parametrize("game", GAMES, ids=named)
async def test_a_game_without_products_still_refuses_them(game: Game, local):
    if game.product is not None:
        return
    with pytest.raises(UnsupportedResourceError):
        await getattr(local, game.attribute).get_product("x")


# ── Opening, images, plans and closing ───────────────────────────────────────

def test_disabled_storage_is_refused():
    with pytest.raises(ConfigError, match="storage.enabled is false"):
        LocalScrydex(ScrydexConfig(storage={"enabled": False}))


def test_a_missing_database_is_refused_and_not_made(db_path):
    with pytest.raises(StorageError, match="no database at"):
        LocalScrydex(ScrydexConfig(storage={"db_path": db_path}))
    assert not db_path.exists()


async def test_a_plan_is_never_required(filled, open_local, api):
    api.transport.reset()
    local = open_local(plan="starter")
    await local.require(*Feature)
    game  = BY_NAME["pokemon"]
    assert await local.pokemon.get_card(game.card["id"], graded_prices=True)
    assert sent_nothing(api)


async def test_a_size_cap_never_prunes_stored_answers(
    filled, open_local, db_path,
):
    capped = {"db_path": db_path, "max_response_bytes": 1}
    stats  = await open_local(storage=capped).storage.stats()
    assert stats.responses[0]


async def test_images_still_work(filled, open_local, tmp_path):
    images = AsyncMockTransport(fallback=lambda request: Response(
        200, {"content-type": "image/png"}, b"png", request,
    ))
    local  = open_local(images, images={"directory": tmp_path / "images"})
    assert await local.images.get_bytes(IMAGE) == b"png"
    assert len(images.calls) == 1


async def test_a_closed_local_client_refuses_every_game(local):
    async with local:
        pass
    await local.close()
    for game in GAMES:
        with pytest.raises(Exception, match="closed"):
            await getattr(local, game.attribute).get_card(game.card["id"])


async def test_a_closed_local_client_cannot_be_entered(local: LocalScrydex):
    await local.close()
    with pytest.raises(LibraryError, match="closed"):
        async with local:
            pass
