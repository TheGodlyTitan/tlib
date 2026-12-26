"""Sealed products: served for Pokémon and One Piece, refused elsewhere."""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta

import pytest

from scrydex import UnsupportedResourceError

from support.games import GAMES, PRODUCT_GAMES

if TYPE_CHECKING:
    from support.fake_api import FakeAPI
    from support.games import Game


WITHOUT = tuple(game for game in GAMES if game.product is None)


def named(game: Game) -> str:
    return game.attribute


def test_two_games_serve_products():
    assert [named(game) for game in PRODUCT_GAMES] == ["pokemon", "one_piece"]


@pytest.mark.parametrize("game", PRODUCT_GAMES, ids=named)
async def test_a_product_is_bought_once(
    game: Game, open_client, api: FakeAPI,
):
    client = open_client(game.client)
    for _ in range(2):
        product = await client.get_product(game.sealed["id"])
    assert type(product) is game.product_model
    assert api.paths == [f"{game.base}/sealed/{product.id}"]
    entities = (await client.storage.stats()).entities
    assert entities[f"scrydex_{game.attribute}_products"][0] == 1


@pytest.mark.parametrize("game", PRODUCT_GAMES, ids=named)
async def test_product_collections_are_walked_once(
    game: Game, open_client, api: FakeAPI,
):
    client = open_client(game.client)
    within = game.expansion["id"]
    for _ in range(2):
        found    = [each async for each in client.get_all_products()]
        expanded = await client.get_expansion_products(within)
    assert [type(each) for each in found + expanded] == [
        game.product_model,
    ] * 2
    assert api.paths[0] == f"{game.base}/sealed"
    # The whole collection was read, but not this expansion's own.
    assert api.paths[1:] == [f"{game.base}/expansions/{within}/sealed"]


@pytest.mark.parametrize("game", PRODUCT_GAMES, ids=named)
async def test_products_are_searched_and_synced(
    game: Game, open_client, api: FakeAPI,
):
    client = open_client(game.client)
    name   = game.sealed["name"]
    found  = await client.search_products(name=name).to_list()
    local  = await client.search_products(name=name, local=True).to_list()
    assert [type(each) for each in found] == [game.product_model]
    assert [each.id for each in local] == [game.sealed["id"]]

    within = game.expansion["id"]
    assert await client.sync_products() == 1
    assert await client.sync_products(expansion_id=within) == 1
    assert await client.sync_products(product_id=game.sealed["id"]) == 1
    assert await client.sync_products(max_age=timedelta(hours=1)) == 0
    assert api.paths == [
        f"{game.base}/sealed",
        f"{game.base}/sealed",
        f"{game.base}/expansions/{within}/sealed",
        f"{game.base}/sealed/{game.sealed["id"]}",
    ]


@pytest.mark.parametrize("game", WITHOUT, ids=named)
@pytest.mark.parametrize("enabled", [True, False])
async def test_a_game_without_products_refuses_every_product_call(
    game: Game, open_client, api: FakeAPI, db_path, enabled: bool,
):
    client = open_client(
        game.client,
        plan    = None,
        storage = {"db_path": db_path} if enabled else {"enabled": False},
    )

    async def walk() -> None:
        async for _ in client.get_all_products():
            pass

    async def search() -> None:
        await client.search_products(name="x").to_list()

    for call in (
        lambda: client.get_product("x"),
        walk,
        lambda: client.get_expansion_products("x"),
        search,
        lambda: client.sync_products(),
        lambda: client.sync_products(product_id="x"),
        lambda: client.sync_products(expansion_id="x"),
    ):
        with pytest.raises(UnsupportedResourceError) as refused:
            await call()
        assert (refused.value.tcg, refused.value.resource) == (
            game.segment, "products",
        )
    assert (api.requests, api.usage_reads) == ([], 0)


@pytest.mark.parametrize("game", PRODUCT_GAMES, ids=named)
@pytest.mark.parametrize("kind", ["expansions", "products"])
async def test_a_limit_stops_a_search_from_buying_more(
    game: Game, kind: str, open_client, api: FakeAPI,
):
    path, record = {
        "expansions": ("expansions", game.expansion),
        "products":   ("sealed", game.sealed),
    }[kind]
    api.served[f"{game.base}/{path}"] = [
        {**record, "id": f"id-{n}"} for n in range(150)
    ]
    search = getattr(open_client(game.client), f"search_{kind}")
    found  = await search(name="x", local=False, limit=2).to_list()
    assert len(found) == 2
    assert api.pages == [1]
