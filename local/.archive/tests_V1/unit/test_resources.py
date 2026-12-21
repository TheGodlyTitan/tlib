"""The vertical slice: one resource through every stratum.

Nothing here opens a socket and nothing here spends a credit. The account
endpoint and the card endpoint are both scripted through ``mock_api``,
which sits *below* the real transport, so each test drives the whole
request path of SPEC.md §2 — cache, usage manager, transport, cache write,
validation — rather than a stand-in for it.

The card is the recorded response in ``docs/json/pokemon_card.json``, cut
down to the fields these tests read and inlined, because ``docs/`` is not
installed and CI has to be able to run this.
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from scrydex_v1 import PokemonClient, errors
from scrydex_v1.cache import CacheConfig, CacheTier
from scrydex_v1.cache.manager import cache_key
from scrydex_v1.pokemon import CardSupertype, PokemonCard
from scrydex_v1.pokemon.resources import PokemonCardsResource
from scrydex_v1.resources import Resource
from scrydex_v1.usage import Feature

pytestmark = pytest.mark.anyio

SENTINEL = "SENTINEL-KEY-DO-NOT-PRINT"

USAGE = {
    "data": {
        "total_credits_consumed": 2,
        "overage_credits_consumed": 0,
        "credits_remaining": 4998,
        "period_start": "2026-11-07T23:01:58.000Z",
        "period_end": "2026-12-07T23:01:58.000Z",
        "daily_usage": [],
    }
}

CARD = {
    "id": "sv1-1",
    "name": "Mega Charizard X ex",
    "supertype": "Pokémon",
    "subtypes": ["Stage 2", "MEGA", "ex"],
    "types": ["Fire"],
    "hp": "360",
    "number": "125",
    "rarity": "Special Illustration Rare",
    "regulation_mark": "I",
    "images": [
        {
            "type": "front",
            "small": "https://images.scrydex.com/pokemon/me2-125/small",
            "medium": "https://images.scrydex.com/pokemon/me2-125/medium",
            "large": "https://images.scrydex.com/pokemon/me2-125/large",
        }
    ],
    "expansion": {"id": "me2", "name": "Phantasmal Flames", "code": "PFL"},
    "variants": [
        {
            "name": "holofoil",
            "marketplaces": [
                {
                    "name": "tcgplayer",
                    "product_id": "662184",
                    "purchase_url": "https://scrydex.com/pokemon/cards/sv1-1",
                }
            ],
        }
    ],
}

# The block the API puts on every single-record response. It is Scrydex
# reporting its own cache, it is not card data, and the cache keeps it.
METADATA = {
    "source": "api",
    "timestamp": "2026-11-12T05:38:07Z",
    "key": "/pokemon/v1/cards/sv1-1",
}


def card_body(**overrides) -> dict:
    """The single-record envelope: ``data`` beside ``_cache_metadata``."""
    return {"data": {**CARD, **overrides}, "_cache_metadata": METADATA}


# The version is a segment of the key, so the key a resource writes
# under is the one this builds: both name v1 because the path does.
KEY = cache_key("pokemon", "cards", "sv1-1", version="v1")


@pytest.fixture
def build(mock_api, cache_db: Path):
    """A real client over the real transport over a scripted API.

    Every credential, the plan and the cache are passed explicitly, so a
    developer's own ``SCRYDEX_*`` variables and the repository's ``.env``
    cannot decide what these tests measure. The first scripted answer is
    always the account read the client performs on entering its context.
    """

    def factory(*script, **overrides):
        transport = mock_api(httpx.Response(200, json=USAGE), *script)
        client = PokemonClient(
            SENTINEL,
            "team-1",
            plan="starter",
            cache=CacheConfig(path=cache_db),
            transport=transport,
            **overrides,
        )
        return client, transport

    return factory


def paths(transport) -> list[str]:
    return [request.url.path for request in transport.requests]


# --- The retrieval contract, one test per row -------------------------------


async def test_get_returns_a_model_and_the_second_call_makes_no_request(
    build,
) -> None:
    """The stage's first exit criterion, and the reason the cache exists."""
    client, transport = build(httpx.Response(200, json=card_body()))
    async with client:
        first = await client.cards.get("sv1-1")
        second = await client.cards.get("sv1-1")

    assert isinstance(first, PokemonCard)
    assert first.supertype is CardSupertype.POKEMON
    assert first.expansion.name == "Phantasmal Flames"
    assert second == first
    # The account read and one card. The second get() sent nothing.
    assert paths(transport) == ["/account/v1/usage", "/pokemon/v1/cards/sv1-1"]


async def test_get_with_fallback_false_never_requests(build) -> None:
    client, transport = build()
    async with client:
        assert await client.cards.get("sv1-1", fallback=False) is None

    assert paths(transport) == ["/account/v1/usage"]


async def test_get_with_fallback_false_serves_a_cached_record(build) -> None:
    client, transport = build(httpx.Response(200, json=card_body()))
    async with client:
        await client.cards.get("sv1-1")
        offline = await client.cards.get("sv1-1", fallback=False)

    assert offline is not None and offline.id == "sv1-1"
    assert len(transport.requests) == 2


async def test_fetch_always_requests_and_refreshes_the_cache(build) -> None:
    client, transport = build(
        httpx.Response(200, json=card_body()),
        httpx.Response(200, json=card_body(name="Renamed")),
    )
    async with client:
        await client.cards.get("sv1-1")
        fetched = await client.cards.fetch("sv1-1")
        cached = await client.cards.get("sv1-1")

    assert fetched.name == "Renamed"
    # fetch() wrote, so the following get() served the new record and the
    # request count stopped at three.
    assert cached.name == "Renamed"
    assert len(transport.requests) == 3


async def test_fetch_with_refresh_false_leaves_the_cache_untouched(build) -> None:
    client, transport = build(
        httpx.Response(200, json=card_body()),
        httpx.Response(200, json=card_body(name="Renamed")),
    )
    async with client:
        await client.cards.get("sv1-1")
        fetched = await client.cards.fetch("sv1-1", refresh=False)
        cached = await client.cards.get("sv1-1")

    assert fetched.name == "Renamed"
    assert cached.name == "Mega Charizard X ex"
    assert len(transport.requests) == 3


async def test_a_card_that_does_not_exist_raises_not_found(build) -> None:
    """``get()`` returns ``None`` only with ``fallback=False``.

    With the fallback enabled the API answered, and the answer was
    negative.
    """
    client, transport = build(
        httpx.Response(
            404,
            json={"error": "Card not found", "_cache_metadata": METADATA},
        )
    )
    async with client:
        with pytest.raises(errors.NotFoundError):
            await client.cards.get("nope-1")
        assert await client.cache.get(cache_key("pokemon", "cards", "nope-1")) is None


# --- Nothing reaches the transport without the cache and the manager --------


async def test_the_credit_budget_stops_the_request_before_it_is_sent(build) -> None:
    # Scripted to fail rather than to answer: testing.md asks this row to be
    # proven "with a transport that fails if called", which is stronger than
    # counting requests after the fact — the test cannot pass having sent one.
    client, transport = build(
        RuntimeError("the budget did not stop the request"), max_credits=3
    )
    async with client:
        # The budget is 3, the account has consumed 2, and one card reserves
        # 1 × (1 + max_retries) = 4.
        with pytest.raises(errors.UsageLimitError) as raised:
            await client.cards.get("sv1-1")

    assert raised.value.cost == 4
    assert paths(transport) == ["/account/v1/usage"]


async def test_a_feature_the_plan_lacks_is_refused_before_sending(
    build, monkeypatch
) -> None:
    """``requires`` is read by the manager before anything is sent."""
    monkeypatch.setattr(PokemonCardsResource, "requires", Feature.VISION)
    client, transport = build(RuntimeError("the gate did not stop the request"))
    async with client:
        with pytest.raises(errors.FeatureUnavailableError) as raised:
            await client.cards.get("sv1-1")

    assert raised.value.required_plan.value == "growth"
    assert paths(transport) == ["/account/v1/usage"]


async def test_a_cache_hit_is_counted_as_a_hit_and_not_as_a_request(build) -> None:
    client, _ = build(httpx.Response(200, json=card_body()))
    async with client:
        await client.cards.get("sv1-1")
        await client.cards.get("sv1-1")
        tracker = client._usage.tracker

    assert (tracker.cache_hits, tracker.cache_misses) == (1, 1)
    # The account read and the card. The hit is not among them.
    assert tracker.endpoints["pokemon/cards"] == 1


async def test_the_reservation_is_settled_against_the_attempts_made(build) -> None:
    client, _ = build(httpx.Response(200, json=card_body()))
    async with client:
        await client.cards.get("sv1-1")
        tracker = client._usage.tracker

    # One attempt, so one credit consumed and nothing left on hold — the
    # other three of the retry budget went back.
    assert (tracker.consumed, tracker.reserved) == (3, 0)


async def test_a_failed_request_is_consumed_and_not_refunded(build) -> None:
    client, _ = build(httpx.Response(401, json={"error": "nope"}))
    async with client:
        with pytest.raises(errors.AuthenticationError):
            await client.cards.get("sv1-1")
        tracker = client._usage.tracker

    # A 401 is not retried, so one attempt billed, and the hold is released.
    assert (tracker.consumed, tracker.reserved) == (3, 0)


# --- The cache is written before validation is attempted --------------------


async def test_a_payload_that_fails_validation_is_in_the_cache_first(build) -> None:
    """The response was paid for, so a model that cannot parse it loses nothing."""
    broken = card_body(name=None)
    client, transport = build(httpx.Response(200, json=broken))
    async with client:
        with pytest.raises(errors.ModelValidationError) as raised:
            await client.cards.get("sv1-1")

        assert raised.value.raw_data == broken
        assert raised.value.model is PokemonCard
        assert raised.value.validation_error is not None
        assert await client.cache.get(KEY) == broken

        # A later get() reads it from the cache and fails the same way,
        # without a second request.
        with pytest.raises(errors.ModelValidationError):
            await client.cards.get("sv1-1")

    assert len(transport.requests) == 2


async def test_an_unrecognised_enum_value_raises_and_is_kept(build) -> None:
    """D-9: strict enums, and the loud failure is how the SDK learns."""
    unknown = card_body(supertype="Fossil")
    client, transport = build(httpx.Response(200, json=unknown))
    async with client:
        with pytest.raises(errors.ModelValidationError) as raised:
            await client.cards.get("sv1-1")

        assert "Fossil" in str(raised.value.validation_error)
        assert await client.cache.get(KEY) == unknown

    assert len(transport.requests) == 2


async def test_a_response_with_no_data_envelope_is_a_model_failure(build) -> None:
    client, _ = build(httpx.Response(200, json=[1, 2, 3]))
    async with client:
        with pytest.raises(errors.ModelValidationError) as raised:
            await client.cards.get("sv1-1")

    assert raised.value.raw_data == [1, 2, 3]


async def test_cache_metadata_is_dropped_before_validation_and_kept_in_the_cache(
    build,
) -> None:
    client, _ = build(httpx.Response(200, json=card_body()))
    async with client:
        card = await client.cards.get("sv1-1")
        stored = await client.cache.get(KEY)

    assert not hasattr(card, "_cache_metadata")
    assert stored["_cache_metadata"] == METADATA


async def test_the_record_is_cached_in_the_long_tier(build) -> None:
    client, _ = build(httpx.Response(200, json=card_body()))
    async with client:
        await client.cards.get("sv1-1")
        rows, _ = await client.cache._run(
            "get", "SELECT tier, expires_at FROM scrydex_records WHERE key = ?", (KEY,)
        )

    assert rows == [(CacheTier.LONG.value, None)]


# --- Language ---------------------------------------------------------------


async def test_the_language_is_a_path_segment_and_part_of_the_key(build) -> None:
    client, transport = build(
        httpx.Response(200, json=card_body()),
        httpx.Response(200, json=card_body(name="リザードン")),
    )
    async with client:
        english = await client.cards.get("sv1-1", language="en")
        japanese = await client.cards.get("sv1-1", language="ja")

    assert english.name != japanese.name
    assert paths(transport)[1:] == [
        "/pokemon/v1/en/cards/sv1-1",
        "/pokemon/v1/ja/cards/sv1-1",
    ]


async def test_the_client_language_is_the_default_and_the_call_beats_it(build) -> None:
    client, transport = build(
        httpx.Response(200, json=card_body()),
        httpx.Response(200, json=card_body()),
        language="en",
    )
    async with client:
        await client.cards.get("sv1-1")
        await client.cards.get("sv1-1", language="ja")

    assert paths(transport)[1:] == [
        "/pokemon/v1/en/cards/sv1-1",
        "/pokemon/v1/ja/cards/sv1-1",
    ]


# --- The shape of a resource ------------------------------------------------


def test_a_concrete_resource_declares_only_the_five() -> None:
    """resources.md: path, model, tier, credits, requires. Nothing else."""
    declared = {
        name
        for name in vars(PokemonCardsResource)
        if not name.startswith("__")
    }
    assert declared == {"path", "model", "tier", "credits", "requires"}


def test_the_domain_and_the_endpoint_are_derived_from_the_path(build) -> None:
    client, _ = build()
    assert (client.cards.domain, client.cards.resource) == ("pokemon", "cards")
    assert client.cards.endpoint == "pokemon/cards"


def test_the_resource_holds_the_clients_own_infrastructure(build) -> None:
    client, _ = build()
    assert client.cards._http is client._http
    assert client.cards._cache is client._cache
    assert client.cards._usage is client._usage


SOURCE = Path(__file__).resolve().parents[2] / "src" / "scrydex"


def test_the_domain_and_surface_strata_never_import_httpx() -> None:
    """Resources never construct a transport, and clients never import one."""
    offenders = [
        path.relative_to(SOURCE).as_posix()
        for directory in ("pokemon", "clients", "models", "resources")
        for path in (SOURCE / directory).rglob("*.py")
        if "import httpx" in path.read_text(encoding="utf-8")
        and "TYPE_CHECKING" not in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_the_transport_is_reached_from_exactly_one_place() -> None:
    """One call site, and it is the one that reserves credits first.

    A second ``_http.get`` anywhere above ``usage/`` would be a route to
    the API that skips the cache, the limiter, or both.
    """
    callers = [
        path.relative_to(SOURCE).as_posix()
        for path in SOURCE.rglob("*.py")
        if "_http.get(" in path.read_text(encoding="utf-8")
    ]
    assert callers == ["resources/base.py"]
    body = (SOURCE / "resources" / "base.py").read_text(encoding="utf-8")
    request = body[body.index("    async def _request(") :]
    assert request.index("self._usage.reserve(") < request.index("self._http.get(")


def test_the_base_declares_no_endpoint_of_its_own() -> None:
    assert not hasattr(Resource, "path")
