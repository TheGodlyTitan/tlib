"""What every game's own client does with that game's recorded answers."""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta

import pytest

from scrydex import PlanAccessError, UnsupportedLanguageError
from scrydex.lib.language_code import LanguageCode

from support.games import GAMES

if TYPE_CHECKING:
    from support.fake_api import FakeAPI
    from support.games import Game


EVERY = {"pop_reports": True, "raw_prices": True, "graded_prices": True}


@pytest.fixture(params=GAMES, ids=lambda game: game.attribute)
def game(request: pytest.FixtureRequest) -> Game:
    return request.param


@pytest.fixture
def client(game, open_client):
    return open_client(game.client)


async def rows(client) -> dict[str, int]:
    """Return how many rows each table holds."""
    entities = (await client.storage.stats()).entities
    return {table: held for table, (held, _) in entities.items()}


# ── Reads ────────────────────────────────────────────────────────────────────

async def test_a_card_is_bought_once_from_its_games_path(
    game: Game, client, api: FakeAPI, open_client,
):
    for _ in range(2):
        card = await client.get_card(game.card["id"])
    later = await open_client(game.client).get_card(game.card["id"])
    assert type(card) is game.card_model
    assert card.id == later.id == game.card["id"]
    assert api.paths == [f"{game.base}/cards/{card.id}"]


async def test_a_cards_expansion_needs_no_second_request(
    game: Game, client, api: FakeAPI,
):
    await client.get_card(game.card["id"])
    expansion = await client.get_expansion(game.expansion["id"])
    assert type(expansion) is game.expansion_model
    assert len(api.requests) == 1


async def test_an_expansion_is_bought_from_its_games_path(
    game: Game, client, api: FakeAPI,
):
    for _ in range(2):
        expansion = await client.get_expansion(game.expansion["id"])
    assert type(expansion) is game.expansion_model
    assert api.paths == [f"{game.base}/expansions/{expansion.id}"]


async def test_all_cards_are_walked_once(game: Game, client, api: FakeAPI):
    for _ in range(2):
        cards = [card async for card in client.get_all_cards()]
    assert [type(card) for card in cards] == [game.card_model]
    assert api.paths == [f"{game.base}/cards"]


async def test_all_expansions_are_walked_once(
    game: Game, client, api: FakeAPI,
):
    for _ in range(2):
        found = [each async for each in client.get_all_expansions()]
    assert [type(each) for each in found] == [game.expansion_model]
    assert api.paths == [f"{game.base}/expansions"]


async def test_an_expansions_cards_are_walked_once(
    game: Game, client, api: FakeAPI,
):
    for _ in range(2):
        cards = await client.get_expansion_cards(game.expansion["id"])
    assert [type(card) for card in cards] == [game.card_model]
    assert api.paths == [
        f"{game.base}/expansions/{game.expansion["id"]}/cards",
    ]


async def test_prices_and_reports_are_asked_for_and_held(
    game: Game, client, api: FakeAPI,
):
    await client.get_card(game.card["id"])
    card = await client.get_card(game.card["id"], **EVERY)
    await client.get_expansion_cards(game.expansion["id"], **EVERY)
    assert {price.type for price in card.variants[0].prices} == {
        "raw", "graded",
    }
    assert [query["include"] for _, query in api.requests] == [
        "prices,pop_reports",
        "prices,pop_reports",
    ]


@pytest.mark.parametrize("feature", EVERY)
async def test_a_plan_without_a_feature_sends_nothing(
    game: Game, open_client, api: FakeAPI, feature: str,
):
    client = open_client(game.client, plan="starter")
    if feature == "raw_prices":
        await client.get_card(game.card["id"], raw_prices=True)
        return
    with pytest.raises(PlanAccessError):
        await client.get_card(game.card["id"], **{feature: True})
    assert api.requests == []


# ── Searches ─────────────────────────────────────────────────────────────────

async def test_cards_are_searched_in_the_api_then_the_database(
    game: Game, client, api: FakeAPI,
):
    name  = game.card["name"]
    found = await client.search_cards(name=name, local=False).to_list()
    local = await client.search_cards(name=name, local=True).to_list()
    assert [type(card) for card in found] == [game.card_model]
    assert [card.id for card in local] == [game.card["id"]]
    assert api.paths == [f"{game.base}/cards"]
    assert "name" in api.requests[0][1]["q"]


async def test_expansions_are_searched_in_the_api_then_the_database(
    game: Game, client, api: FakeAPI,
):
    name  = game.expansion["name"]
    found = await client.search_expansions(name=name, local=False).to_list()
    local = await client.search_expansions(name=name, local=True).to_list()
    assert [type(each) for each in found] == [game.expansion_model]
    assert [each.id for each in local] == [game.expansion["id"]]
    assert api.paths == [f"{game.base}/expansions"]
    assert "name" in api.requests[0][1]["q"]


# ── Syncs ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("scope, path", [
    ("all",       "/cards"),
    ("expansion", "/expansions/{expansion}/cards"),
    ("card",      "/cards/{card}"),
])
async def test_a_card_sync_buys_again_unless_young_enough(
    game: Game, client, api: FakeAPI, scope: str, path: str,
):
    asked = {
        "all":       {},
        "expansion": {"expansion_id": game.expansion["id"]},
        "card":      {"card_id": game.card["id"]},
    }[scope]
    assert await client.sync_cards(**asked) == 1
    assert await client.sync_cards(**asked) == 1
    assert await client.sync_cards(**asked, max_age=timedelta(hours=1)) == 0
    wanted = path.format(
        expansion=game.expansion["id"], card=game.card["id"],
    )
    assert api.paths == [game.base + wanted] * 2


async def test_an_expansion_sync_buys_again(
    game: Game, client, api: FakeAPI,
):
    expansion_id = game.expansion["id"]
    assert await client.sync_expansions() == 1
    assert await client.sync_expansions(expansion_id=expansion_id) == 1
    assert await client.sync_expansions(max_age=timedelta(hours=1)) == 0
    assert api.paths == [
        f"{game.base}/expansions",
        f"{game.base}/expansions/{expansion_id}",
    ]


@pytest.mark.parametrize("scoped", [False, True])
async def test_a_catalog_sync_fills_the_games_own_tables(
    game: Game, client, api: FakeAPI, scoped: bool,
):
    expansion_id = game.expansion["id"]
    within       = f"{game.base}/expansions/{expansion_id}"
    paths        = (
        [within, f"{within}/cards", f"{within}/sealed"] if scoped else
        [f"{game.base}/{kind}" for kind in ("expansions", "cards", "sealed")]
    )
    sealed       = game.product is not None

    result = await client.sync_catalog(
        **({"expansion_id": expansion_id} if scoped else {}),
    )

    assert tuple(result) == (1, 1, int(sealed))
    assert api.paths == (paths if sealed else paths[:2])
    prefix = f"scrydex_{game.attribute}"
    held   = await rows(client)
    assert all(table.startswith(f"{prefix}_") for table in held), held
    assert held.pop(f"{prefix}_prices")
    assert held == {
        f"{prefix}_cards":      1,
        f"{prefix}_expansions": 1,
        **({f"{prefix}_products": 1} if sealed else {}),
    }


# ── Languages ────────────────────────────────────────────────────────────────

SYNCS = ("sync_cards", "sync_expansions", "sync_catalog")


@pytest.mark.parametrize("language", ["ja", "en", LanguageCode.JAPANESE])
@pytest.mark.parametrize("sync", SYNCS)
async def test_only_pokemon_takes_a_language(
    game: Game, open_client, api: FakeAPI, sync: str, language: str,
):
    # No plan is configured, so anything sent would be a usage read first.
    client = open_client(game.client, plan=None)
    if game.attribute != "pokemon":
        with pytest.raises(UnsupportedLanguageError) as refused:
            await getattr(client, sync)(language=language)
        assert (refused.value.tcg, refused.value.supported) == (
            game.segment, (),
        )
        assert (api.requests, api.usage_reads) == ([], 0)
        return
    code = "en" if language == "en" else "ja"
    for kind in ("cards", "expansions"):
        api.served[f"{game.base}/{code}/{kind}"] = api.served[
            f"{game.base}/{kind}"
        ]
    await getattr(client, sync)(language=language)
    expected = {
        "sync_cards":      [f"{code}/cards"],
        "sync_expansions": [f"{code}/expansions"],
        # Products are not separated by language.
        "sync_catalog":    [f"{code}/expansions", f"{code}/cards", "sealed"],
    }[sync]
    assert api.paths == [f"{game.base}/{path}" for path in expected]


@pytest.mark.parametrize("sync", SYNCS)
async def test_an_unknown_language_is_refused_before_a_request(
    game: Game, open_client, api: FakeAPI, sync: str,
):
    client = open_client(game.client, plan=None)
    with pytest.raises(UnsupportedLanguageError):
        await getattr(client, sync)(language="fr")
    assert (api.requests, api.usage_reads) == ([], 0)
