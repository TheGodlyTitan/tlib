"""Runs the Scrydex sketch against a mock transport.

Proves the sketch resolves the paths ``docs/api-endpoints.md`` records,
which is the only claim it makes. It does not reproduce the real SDK's
behaviour and is not a test of it.
"""
from __future__ import annotations
import asyncio

import pytest

from endpoint.testing import AsyncMockTransport, Route

from scrydex.client import CardNotFoundError, ScrydexGame, Scrydex
from scrydex.models import Card, Page


CARD = {
    "id":        "base1-4",
    "name":      "Charizard",
    "expansion": "base1",
    "number":    "4",
    "rarity":    "Rare Holo",
}

CARD_PAGE = {
    "page":        1,
    "page_size":   100,
    "count":       1,
    "total_count": 48186,
    "data":        [CARD],
}

EXPANSION = {"id": "base1", "name": "Base Set", "code": "BS"}

EXPANSION_PAGE = {
    "page":        1,
    "page_size":   100,
    "count":       1,
    "total_count": 464,
    "data":        [EXPANSION],
}

PRICE_PAGE = {
    "page":        1,
    "page_size":   100,
    "count":       2,
    "total_count": 2,
    "data":        [
        {"date": "2026-12-01", "price": 412.50, "currency": "USD"},
        {"date": "2026-12-02", "price": 408.00, "currency": "USD"},
    ],
}

LISTING_PAGE = {
    "page":        1,
    "page_size":   100,
    "count":       1,
    "total_count": 1,
    "data":        [{
        "id":          "lst_1",
        "marketplace": "tcgplayer",
        "condition":   "NM",
        "price":       415.00,
    }],
}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def transport():
    return AsyncMockTransport([
        Route.json("GET", "/pokemon/v1/cards",                       CARD_PAGE),
        Route.json("GET", "/pokemon/v1/cards/base1-4",               CARD),
        Route.json("GET", "/pokemon/v1/cards/base1-4/price_history", PRICE_PAGE),
        Route.json("GET", "/pokemon/v1/cards/base1-4/listings",      LISTING_PAGE),
        Route.json("GET", "/pokemon/v1/expansions",                  EXPANSION_PAGE),
        Route.json("GET", "/pokemon/v1/expansions/base1",            EXPANSION),
        Route.json("GET", "/pokemon/v1/expansions/base1/cards",      CARD_PAGE),
        Route.json("GET", "/pokemon/v1/expansions/base1/sealed",     CARD_PAGE),
        Route.json("GET", "/pokemon/v1/sealed",                      CARD_PAGE),
        Route.json("GET", "/lorcana/v1/cards",                       CARD_PAGE),
        Route.json("GET", "/lorcana/v1/cards/crd_1",                 CARD),
        Route.json("GET", "/magicthegathering/v1/cards",             CARD_PAGE),
        Route.json("GET", "/onepiece/v1/cards",                      CARD_PAGE),
        Route.json("GET", "/v1/account/usage", {
            "total_credits_consumed":   120,
            "overage_credits_consumed": 0,
            "credits_remaining":        4880,
            "period_start":             "2026-12-01",
            "period_end":               "2026-12-31",
        }),
    ])


@pytest.fixture
def client(transport):
    return Scrydex(api_key="test-key", transport=transport)


# ── Documented Paths ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("call, expected", [
    ("pokemon_cards.search",      "/pokemon/v1/cards"),
    ("pokemon_expansions.search", "/pokemon/v1/expansions"),
    ("pokemon_sealed.search",     "/pokemon/v1/sealed"),
    ("lorcana_cards.search",      "/lorcana/v1/cards"),
    ("mtg_cards.search",          "/magicthegathering/v1/cards"),
    ("one_piece_cards.search",    "/onepiece/v1/cards"),
])
def test_each_game_mounts_at_its_documented_path(
    client, transport, call, expected,
):
    namespace_name, method = call.split(".")

    async def go():
        component = getattr(client, namespace_name)
        return await getattr(component, method)()

    run(go())
    assert transport.last.path == expected


def test_a_card_retrieve_resolves(client, transport):
    async def go():
        return await client.pokemon_cards.retrieve("base1-4")

    card = run(go())
    assert isinstance(card, Card)
    assert card.name         == "Charizard"
    assert card.expansion_id == "base1"
    assert transport.last.path == "/pokemon/v1/cards/base1-4"


def test_a_sub_resource_resolves_beneath_its_card(client, transport):
    async def go():
        return await client.pokemon_cards.price_history.list("base1-4")

    page = run(go())
    assert transport.last.path == "/pokemon/v1/cards/base1-4/price_history"
    assert page.data[0].date  == "2026-12-01"
    assert page.data[0].price == 412.50


def test_listings_resolve_beneath_their_card(client, transport):
    async def go():
        return await client.pokemon_cards.listings.list("base1-4")

    page = run(go())
    assert transport.last.path == "/pokemon/v1/cards/base1-4/listings"
    assert page.data[0].marketplace == "tcgplayer"


def test_expansion_cards_resolve_beneath_their_expansion(client, transport):
    async def go():
        return await client.pokemon_expansions.cards.list("base1")

    run(go())
    assert transport.last.path == "/pokemon/v1/expansions/base1/cards"


def test_the_account_namespace_sits_outside_any_game(client, transport):
    async def go():
        return await client.account.usage()

    usage = run(go())
    assert usage.credits_remaining == 4880
    assert transport.last.path == "/v1/account/usage"


# ── One Declaration, Many Mounts ─────────────────────────────────────────────

def test_one_cards_class_serves_every_game(client, transport):
    """The same declaration resolves a different path per mount."""
    async def go():
        await client.pokemon_cards.retrieve("base1-4")
        first = transport.last.path
        await client.lorcana_cards.retrieve("crd_1")
        return first, transport.last.path

    pokemon, lorcana = run(go())
    assert pokemon == "/pokemon/v1/cards/base1-4"
    assert lorcana == "/lorcana/v1/cards/crd_1"


def test_a_game_declares_only_what_its_api_serves():
    """MTG serves no sealed products, so no such attribute exists."""
    assert hasattr(Scrydex, "pokemon_sealed")
    assert not hasattr(Scrydex, "mtg_sealed")


# ── Paging ───────────────────────────────────────────────────────────────────

def test_the_paging_envelope_decodes(client):
    async def go():
        return await client.pokemon_cards.search(q="name:Charizard")

    page = run(go())
    assert isinstance(page, Page)
    assert page.total_count == 48186
    assert page.has_more is True
    assert page.next_page == 2


def test_paging_parameters_are_sent(client, transport):
    async def go():
        return await client.pokemon_cards.search(q="name:Pikachu", page=3)

    run(go())
    assert transport.last.query_map == {
        "q":         ["name:Pikachu"],
        "page":      ["3"],
        "page_size": ["100"],
    }


def test_the_last_page_reports_no_successor(client, transport):
    transport.add(Route.json("GET", "/pokemon/v1/cards", {
        "page":        482,
        "page_size":   100,
        "count":       86,
        "total_count": 48186,
        "data":        [CARD],
    }))

    async def go():
        return await client.pokemon_cards.search(page=482)

    page = run(go())
    assert page.has_more is False
    assert page.next_page is None


# ── Authentication ───────────────────────────────────────────────────────────

def test_the_api_key_goes_in_the_documented_header(client, transport):
    async def go():
        return await client.pokemon_cards.retrieve("base1-4")

    run(go())
    assert transport.last.headers["X-Api-Key"] == "test-key"


def test_the_key_never_appears_in_a_repr(client):
    assert "test-key" not in repr(client)


# ── Errors ───────────────────────────────────────────────────────────────────

def test_a_missing_card_raises_the_sdk_error(client, transport):
    transport.add(Route.json(
        "GET",
        "/pokemon/v1/cards/absent",
        {"detail": "Card not found."},
        status = 404,
    ))

    async def go():
        return await client.pokemon_cards.retrieve("absent")

    with pytest.raises(CardNotFoundError) as caught:
        run(go())

    assert caught.value.detail == "Card not found."


def test_the_sdk_error_is_catchable_as_the_framework_error(client, transport):
    from endpoint import NotFoundError

    transport.add(Route.json(
        "GET", "/pokemon/v1/cards/absent", {"detail": "x"}, status=404,
    ))

    async def go():
        return await client.pokemon_cards.retrieve("absent")

    with pytest.raises(NotFoundError):
        run(go())


# ── The Game-Bound Alternative ───────────────────────────────────────────────

def test_a_client_bound_game_fills_its_path(transport):
    client = ScrydexGame(api_key="k", game="pokemon", transport=transport)

    async def go():
        return await client.cards.retrieve("base1-4")

    card = run(go())
    assert isinstance(card, Card)
    assert transport.last.path == "/pokemon/v1/cards/base1-4"


def test_the_bound_game_reaches_every_namespace(transport):
    client = ScrydexGame(api_key="k", game="pokemon", transport=transport)

    async def go():
        await client.expansions.search()
        return transport.last.path

    assert run(go()) == "/pokemon/v1/expansions"


def test_two_bound_clients_do_not_share_their_game(transport):
    pokemon = ScrydexGame(api_key="k", game="pokemon", transport=transport)
    lorcana = ScrydexGame(api_key="k", game="lorcana", transport=transport)

    async def go():
        await pokemon.cards.search()
        first = transport.last.path
        await lorcana.cards.search()
        return first, transport.last.path

    one, two = run(go())
    assert one == "/pokemon/v1/cards"
    assert two == "/lorcana/v1/cards"
