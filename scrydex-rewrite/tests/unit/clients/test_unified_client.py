"""`Scrydex`: six namespaces on one runtime."""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from scrydex import CreditCapError, LibraryError, Scrydex
from scrydex.events import parse_event
from scrydex.lib import TCG

from support.deliveries import delivery
from support.games import GAMES

if TYPE_CHECKING:
    from support.fake_api import FakeAPI
    from support.games import Game


BY_NAME = {game.attribute: game for game in GAMES}
TAGS    = {game.attribute: TCG(game.segment) for game in GAMES}


@pytest.fixture
def client(open_client):
    return open_client(Scrydex)


def raw_update(game: Game, expansion_id: str):
    name = f"{game.segment}.expansions.prices.raw_updated"
    return parse_event(delivery(name, expansion_id))


def share(api: FakeAPI, *games: Game) -> None:
    """Give these games a card with one ID, in an expansion with one ID."""
    for game in games:
        card = game.card
        card = {
            **card,
            "id":        "same-1",
            "name":      f"{game.attribute} card",
            "expansion": {**card["expansion"], "id": "same"},
        }
        api.served[f"{game.base}/cards/same-1"] = card


@pytest.mark.parametrize("game", GAMES, ids=lambda game: game.attribute)
async def test_each_attribute_is_its_games_namespace(
    game: Game, client, api: FakeAPI,
):
    namespace = getattr(client, game.attribute)
    assert type(namespace) is game.namespace
    card = await namespace.get_card(game.card["id"])
    assert type(card) is game.card_model
    assert api.paths == [f"{game.base}/cards/{card.id}"]


async def test_the_games_share_one_plan_and_one_database(
    open_client, api: FakeAPI,
):
    client = open_client(Scrydex, plan=None)
    for game in GAMES:
        await getattr(client, game.attribute).get_card(game.card["id"])
    assert api.usage_reads == 1
    assert client.plan is not None
    entities = (await client.storage.stats()).entities
    assert {name for name in entities if name.endswith("_cards")} == {
        f"scrydex_{game.attribute}_cards" for game in GAMES
    }


async def test_the_games_share_the_credit_cap(
    client, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    capped = BY_NAME["mtg"]

    def answer(request):
        if capped.segment in request.url:
            return api._answer(request, 403, {
                "error": {"message": "cap", "code": "CREDIT_CAP_HIT"},
            })
        return api(request)

    monkeypatch.setattr(api.transport, "fallback", answer)
    with pytest.raises(CreditCapError):
        await client.mtg.get_card(capped.card["id"])
    for game in GAMES:
        with pytest.raises(CreditCapError):
            await getattr(client, game.attribute).get_card("other")
    assert api.requests == []


async def test_one_id_in_two_games_is_two_records(client, api: FakeAPI):
    share(api, BY_NAME["pokemon"], BY_NAME["lorcana"])
    for _ in range(2):
        pokemon = await client.pokemon.get_card("same-1")
        lorcana = await client.lorcana.get_card("same-1")
        assert (pokemon.name, lorcana.name) == (
            "pokemon card", "lorcana card",
        )
    assert len(api.requests) == 2


@pytest.mark.parametrize("name", BY_NAME)
async def test_an_event_marks_only_its_own_games_rows(
    client, api: FakeAPI, name: str,
):
    share(api, *GAMES)
    for game in GAMES:
        namespace = getattr(client, game.attribute)
        await namespace.get_card("same-1", raw_prices=True)

    await client.dispatch(raw_update(BY_NAME[name], "same"))

    api.requests.clear()
    for game in GAMES:
        namespace = getattr(client, game.attribute)
        await namespace.get_card("same-1", raw_prices=True)
    assert api.paths == [f"{BY_NAME[name].base}/cards/same-1"]


@pytest.mark.parametrize("name", BY_NAME)
async def test_a_handler_can_take_one_games_events(client, name: str):
    seen = []

    @client.event("on_raw_price_update", tcg=TAGS[name])
    async def handler(event) -> None:
        seen.append(event.tcg)

    for game in GAMES:
        await client.dispatch(raw_update(game, "x"))
    assert seen == [TAGS[name]]


@pytest.mark.parametrize("game", GAMES, ids=lambda game: game.attribute)
async def test_a_one_game_client_refuses_a_game_filter(
    game: Game, open_client,
):
    client = open_client(game.client)
    other  = TCG.MTG if game.attribute != "mtg" else TCG.POKEMON

    async def handler(event) -> None:
        pass

    with pytest.raises(ValueError, match="already scoped"):
        client.event("on_raw_price_update", tcg=other)(handler)


async def test_closing_closes_every_game(open_client):
    async with open_client(Scrydex) as client:
        await client.pokemon.get_card(BY_NAME["pokemon"].card["id"])
    await client.close()
    await client.close()
    for game in GAMES:
        namespace = getattr(client, game.attribute)
        with pytest.raises(LibraryError, match="closed"):
            await namespace.get_card(game.card["id"])
        with pytest.raises(LibraryError, match="closed"):
            await namespace.get_expansion(game.expansion["id"])
    with pytest.raises(LibraryError, match="closed"):
        await client.storage.stats()
    with pytest.raises(LibraryError, match="closed"):
        async with client:
            pass
