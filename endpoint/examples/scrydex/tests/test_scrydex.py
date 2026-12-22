"""Runs the Scrydex sketch against trimmed copies of recorded payloads.

The records in ``fixtures`` were captured by the real SDK,
and every expected path is one its ``docs/api-endpoints.md`` lists. The
live API is never called.
"""
from __future__ import annotations
from pathlib import Path
import asyncio
import json

import pytest

from endpoint import (
    InternalServerError,
    AuthenticationError,
    BadRequestError,
    ForbiddenError,
    RateLimitError,
    NotFoundError,
)

from endpoint.testing import AsyncMockTransport, list_operations, Route

from scrydex.credits import credit_cost
from scrydex import (
    CreditBudgetError,
    CreditCapError,
    CreditBudget,
    ScrydexError,
    ScrydexGame,
    Scrydex,
    Card,
    Page,
)


FIXTURES = Path(__file__).parent / "fixtures"


def recorded(name: str) -> dict:
    """Return one recorded record."""
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def page_of(*records: dict, total: int = 1, number: int = 1) -> dict:
    """Return `records` in the envelope a collection arrives in."""
    return {
        "page": number, "page_size": 100, "count": len(records),
        "total_count": total, "data": list(records),
    }


CARD      = recorded("card")
EXPANSION = recorded("expansion")
PRODUCT   = recorded("product")
CARD_PAGE = page_of(CARD, total=48186)
PRODUCTS  = page_of(PRODUCT)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def transport():
    answers = {
        "/pokemon/v1/cards":                       CARD_PAGE,
        "/pokemon/v1/cards/me2-125":               {"data": CARD},
        "/pokemon/v1/cards/me2-125/price_history": page_of(
            recorded("price_point"),
        ),
        "/pokemon/v1/cards/me2-125/listings":      page_of(recorded("listing")),
        "/pokemon/v1/expansions":                  page_of(EXPANSION, total=464),
        "/pokemon/v1/expansions/m6a_ja":           {"data": EXPANSION},
        "/pokemon/v1/expansions/me2/cards":        CARD_PAGE,
        "/pokemon/v1/expansions/me1/sealed":       PRODUCTS,
        "/pokemon/v1/sealed":                      PRODUCTS,
        "/pokemon/v1/sealed/me1-s1":               {"data": PRODUCT},
        "/lorcana/v1/cards":                       page_of(recorded("card_lorcana")),
        "/lorcana/v1/cards/HYPC-1":                {"data": recorded("card_lorcana")},
        "/magicthegathering/v1/cards":             page_of(recorded("card_mtg")),
        "/onepiece/v1/cards":                      CARD_PAGE,
        "/account/v1/usage":                       recorded("usage"),
    }
    return AsyncMockTransport([
        Route.json("GET", path, body) for path, body in answers.items()
    ])


@pytest.fixture
def client(transport):
    return Scrydex("test-key", "team-1", transport=transport)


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


CARD_PATHS      = ("cards", "cards/{key}", "cards/{card_id}/price_history")
EXPANSION_PATHS = ("expansions", "expansions/{key}")
CONTENT_PATHS   = (
    "expansions/{expansion_id}/cards", "expansions/{expansion_id}/sealed",
)
SERVED          = {
    "pokemon": (
        *CARD_PATHS, "cards/{card_id}/listings", *EXPANSION_PATHS,
        *CONTENT_PATHS, "sealed", "sealed/{key}",
    ),
    "lorcana":           (*CARD_PATHS, *EXPANSION_PATHS),
    "magicthegathering": (*CARD_PATHS, *EXPANSION_PATHS),
    "onepiece":          (*CARD_PATHS, *EXPANSION_PATHS, *CONTENT_PATHS),
}
"""What each game serves, from the same document."""


def test_every_operation_is_at_a_documented_path():
    documented = {
        f"/{game}/v1/{path}" for game, paths in SERVED.items() for path in paths
    }
    declared = [info.path for info in list_operations(Scrydex)]
    assert sorted(declared) == sorted({*documented, "/account/v1/usage"})


def test_a_card_retrieve_resolves(client, transport):
    async def go():
        return await client.pokemon_cards.retrieve("me2-125")

    card = run(go())
    assert isinstance(card, Card)
    assert card.name         == "Mega Charizard X ex"
    assert card.expansion.id == "me2"
    assert transport.last.path == "/pokemon/v1/cards/me2-125"


def test_a_sub_resource_resolves_beneath_its_card(client, transport):
    async def go():
        return await client.pokemon_cards.price_history.list("me2-125")

    page = run(go())
    assert transport.last.path == "/pokemon/v1/cards/me2-125/price_history"
    assert page.data[0].date == "2026-03-24"
    assert page.data[0].prices[0].currency == "USD"


def test_listings_resolve_beneath_their_card(client, transport):
    async def go():
        return await client.pokemon_cards.listings.list("me2-125")

    page = run(go())
    assert transport.last.path == "/pokemon/v1/cards/me2-125/listings"
    assert page.data[0].source == "ebay"
    assert page.data[0].price  == 2399.0


def test_expansion_cards_resolve_beneath_their_expansion(client, transport):
    async def go():
        return await client.pokemon_expansions.cards.list("me2")

    run(go())
    assert transport.last.path == "/pokemon/v1/expansions/me2/cards"


def test_the_account_namespace_sits_outside_any_game(client, transport):
    async def go():
        return await client.account.usage()

    usage = run(go())
    assert usage.credits_remaining == 4992
    assert usage.daily_usage[0].credits_consumed == 2
    assert transport.last.path == "/account/v1/usage"


@pytest.mark.parametrize("call, expected", [
    (lambda sx: sx.pokemon_expansions.retrieve("m6a_ja"),
     "/pokemon/v1/expansions/m6a_ja"),
    (lambda sx: sx.pokemon_expansions.sealed.list("me1"),
     "/pokemon/v1/expansions/me1/sealed"),
    (lambda sx: sx.pokemon_sealed.retrieve("me1-s1"),
     "/pokemon/v1/sealed/me1-s1"),
])
def test_the_remaining_operations_decode(client, transport, call, expected):
    run(call(client))
    assert transport.last.path == expected


# ── One Declaration, Many Mounts ─────────────────────────────────────────────

def test_one_cards_class_serves_every_game(client, transport):
    """The same declaration resolves a different path per mount."""
    async def go():
        await client.pokemon_cards.retrieve("me2-125")
        first = transport.last.path
        await client.lorcana_cards.retrieve("HYPC-1")
        return first, transport.last.path

    pokemon, lorcana = run(go())
    assert pokemon == "/pokemon/v1/cards/me2-125"
    assert lorcana == "/lorcana/v1/cards/HYPC-1"


def test_a_game_declares_only_what_its_api_serves():
    """MTG serves no sealed products, so no such attribute exists."""
    assert hasattr(Scrydex, "pokemon_sealed")
    assert not hasattr(Scrydex, "mtg_sealed")


def test_nested_resources_follow_the_same_table(client):
    assert hasattr(client.pokemon_cards, "listings")
    assert hasattr(client.one_piece_expansions, "sealed")
    for cards in (client.lorcana_cards, client.mtg_cards, client.one_piece_cards):
        assert hasattr(cards, "price_history")
        assert not hasattr(cards, "listings")
    for expansions in (client.lorcana_expansions, client.mtg_expansions):
        assert not hasattr(expansions, "cards")
        assert not hasattr(expansions, "sealed")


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


@pytest.mark.parametrize("path, listing", [
    ("/pokemon/v1/cards", lambda sx: sx.pokemon_cards.search),
    ("/pokemon/v1/cards/c/price_history",
     lambda sx: sx.pokemon_cards.price_history.bind(card_id="c").list),
    ("/pokemon/v1/cards/c/listings",
     lambda sx: sx.pokemon_cards.listings.bind(card_id="c").list),
    ("/pokemon/v1/expansions", lambda sx: sx.pokemon_expansions.search),
    ("/pokemon/v1/expansions/e/cards",
     lambda sx: sx.pokemon_expansions.cards.bind(expansion_id="e").list),
    ("/pokemon/v1/expansions/e/sealed",
     lambda sx: sx.pokemon_expansions.sealed.bind(expansion_id="e").list),
    ("/pokemon/v1/sealed", lambda sx: sx.pokemon_sealed.search),
])
def test_every_collection_walks_its_pages(path, listing):
    transport = AsyncMockTransport()
    transport.script(*(
        Route.json("GET", path, page_of(total=150, number=n)) for n in (1, 2)
    ))
    call = listing(Scrydex("k", "t", transport=transport))

    async def go():
        return [page.page async for page in call.pages()]

    assert run(go()) == [1, 2]
    assert transport.last.query_map["page"] == ["2"]


def test_a_walk_keeps_its_filters(client, transport):
    transport.script(
        Route.json("GET", "/pokemon/v1/cards", page_of(CARD, total=101)),
        Route.json("GET", "/pokemon/v1/cards", page_of(CARD, total=101, number=2)),
    )

    async def go():
        return [page async for page in client.pokemon_cards.search.pages(q="x")]

    assert len(run(go())) == 2
    assert transport.last.query_map["q"] == ["x"]


# ── Authentication ───────────────────────────────────────────────────────────

def test_both_credentials_go_in_the_documented_headers(client, transport):
    async def go():
        return await client.pokemon_cards.retrieve("me2-125")

    run(go())
    assert transport.last.headers["X-Api-Key"] == "test-key"
    assert transport.last.headers["X-Team-ID"] == "team-1"


def test_neither_credential_follows_a_redirect_to_another_host(transport):
    class Redirected(Scrydex):
        MAX_REDIRECTS = 1

    transport.add(Route(
        "GET", "/pokemon/v1/cards/moved", 302, b"",
        {"location": "https://other.test/pokemon/v1/cards/me2-125"},
    ))

    client = Redirected("test-key", "team-1", transport=transport)
    run(client.pokemon_cards.retrieve("moved"))
    assert transport.last.url.startswith("https://other.test/")
    assert "X-Api-Key" not in transport.last.headers
    assert "X-Team-ID" not in transport.last.headers


def test_the_key_never_appears_in_a_repr(client):
    assert "test-key" not in repr(client)


# ── Errors ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("error", [
    "Card not found.",
    {"message": "Card not found.", "code": "NOT_FOUND"},
])
def test_a_missing_card_raises_the_sdk_error(client, transport, error):
    transport.add(Route.json(
        "GET", "/pokemon/v1/cards/absent", {"error": error}, status=404,
    ))

    async def go():
        return await client.pokemon_cards.retrieve("absent")

    with pytest.raises(ScrydexError) as caught:
        run(go())

    assert isinstance(caught.value, NotFoundError)
    assert caught.value.detail == "Card not found."


def test_the_sdk_error_is_catchable_as_the_framework_error(client, transport):
    transport.add(Route.json(
        "GET", "/pokemon/v1/cards/absent", {"error": "x"}, status=404,
    ))

    async def go():
        return await client.pokemon_cards.retrieve("absent")

    with pytest.raises(NotFoundError):
        run(go())


@pytest.mark.parametrize("status, expected", [
    (400, BadRequestError),
    (401, AuthenticationError),
    (404, NotFoundError),
    (429, RateLimitError),
    (500, InternalServerError),
    (502, InternalServerError),
    (503, InternalServerError),
    (504, InternalServerError),
])
def test_every_mapped_status_is_a_scrydex_error(status, expected):
    transport = AsyncMockTransport([Route.json(
        "GET", "/account/v1/usage", {"error": "No."}, status,
    )])
    with pytest.raises(ScrydexError, match="No.") as caught:
        run(Scrydex("k", "t", transport=transport).account.usage())
    assert isinstance(caught.value, expected)
    assert caught.value.code is None


@pytest.mark.parametrize("error, capped", [
    ({"message": "Cap reached.", "code": "CREDIT_CAP_HIT"}, True),
    ({"message": "Growth plan only.", "code": "PLAN"}, False),
    ("Forbidden", False),
])
def test_a_reached_cap_is_told_from_a_plan_refusal(error, capped):
    transport = AsyncMockTransport([Route.json(
        "GET", "/pokemon/v1/cards", {"error": error}, 403,
    )])
    with pytest.raises(ForbiddenError) as caught:
        run(Scrydex("k", "t", transport=transport).pokemon_cards.search())
    assert isinstance(caught.value, ScrydexError)
    assert isinstance(caught.value, CreditCapError) is capped
    assert caught.value.code == (
        error["code"] if isinstance(error, dict) else None
    )


# ── Credits ──────────────────────────────────────────────────────────────────

def test_a_cost_is_read_from_the_path():
    assert credit_cost("/pokemon/v1/cards/x") == 1
    assert credit_cost("/pokemon/v1/cards/x/price_history") == 3
    assert credit_cost("/account/v1/usage") == 0


def test_a_spent_budget_refuses_before_sending(transport):
    budget = CreditBudget(4)
    client = Scrydex(
        "k", "t", transport=transport,
        on_request=budget.check, on_response=budget.record,
    )

    async def go():
        await client.pokemon_cards.price_history.list("me2-125")
        await client.pokemon_cards.retrieve("me2-125")
        await client.account.usage()
        with pytest.raises(CreditBudgetError, match="costs 1 credit"):
            await client.pokemon_cards.retrieve("me2-125")

    run(go())
    assert budget.spent == 4
    assert len(transport.calls) == 3


def test_a_failed_request_costs_nothing(transport):
    transport.add(Route.json("GET", "/pokemon/v1/cards/x", {"error": "No"}, 500))
    budget = CreditBudget(5)
    client = Scrydex(
        "k", "t", transport=transport,
        on_request=budget.check, on_response=budget.record,
    )
    with pytest.raises(InternalServerError):
        run(client.pokemon_cards.retrieve("x"))
    assert budget.remaining == 5


# ── The Game-Bound Alternative ───────────────────────────────────────────────

def test_a_client_bound_game_fills_its_path(transport):
    client = ScrydexGame("k", "team-1", game="pokemon", transport=transport)

    async def go():
        return await client.cards.retrieve("me2-125")

    card = run(go())
    assert card.id == "me2-125"
    assert transport.last.path == "/pokemon/v1/cards/me2-125"


def test_the_bound_game_reaches_every_namespace(transport):
    client = ScrydexGame("k", "team-1", game="pokemon", transport=transport)

    async def go():
        await client.expansions.search()
        return transport.last.path

    assert run(go()) == "/pokemon/v1/expansions"


def test_two_bound_clients_do_not_share_their_game(transport):
    pokemon = ScrydexGame("k", "team-1", game="pokemon", transport=transport)
    lorcana = ScrydexGame("k", "team-1", game="lorcana", transport=transport)

    async def go():
        await pokemon.cards.search()
        first = transport.last.path
        await lorcana.cards.search()
        return first, transport.last.path

    one, two = run(go())
    assert one == "/pokemon/v1/cards"
    assert two == "/lorcana/v1/cards"
