"""Events on a client: what goes stale, and how it listens."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
import asyncio
import logging
import socket

import pytest

from scrydex import (
    AuthenticationError,
    ConfigError,
    PokemonClient,
    WebhookSignatureError,
)
from scrydex.events import parse_event
from scrydex.lib import TCG

from support.cases import with_includes
from support.deliveries import (
    GRADED_PRICES,
    POP_REPORTS,
    RAW_PRICES,
    SECRET,
    delivery,
    sign,
)
from support.fake_api import FakeAPI
from support.payloads import payload

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


CARD         = with_includes(payload("card"))
CARD_ID      = CARD["id"]
EXPANSION_ID = CARD["expansion"]["id"]
FEATURES     = ("raw_prices", "graded_prices", "pop_reports")


@pytest.fixture
def api() -> FakeAPI:
    base = "/pokemon/v1"
    return FakeAPI({
        f"{base}/cards/{CARD_ID}": CARD,
        f"{base}/cards":           [CARD],
        f"{base}/expansions/{EXPANSION_ID}/cards": [CARD],
    })


@pytest.fixture
async def client(api: FakeAPI) -> AsyncIterator[PokemonClient]:
    client = api.client(PokemonClient, webhook={"secret": SECRET})
    yield client
    await client.close()


# ── What goes stale ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("name, stale", [
    (RAW_PRICES,    "raw_prices"),
    (GRADED_PRICES, "graded_prices"),
    (POP_REPORTS,   "pop_reports"),
])
async def test_an_event_makes_one_feature_stale(
    client: PokemonClient, api: FakeAPI, name: str, stale: str,
):
    reads = [
        lambda want: client.get_card(CARD_ID, **want),
        lambda want: client.get_expansion_cards(EXPANSION_ID, **want),
        lambda want: anext(client.get_all_cards(**want)),
    ]
    for read in reads:
        await read({})
        await client.dispatch(parse_event(delivery(name, EXPANSION_ID)))
        for feature in FEATURES:
            api.requests.clear()
            await read({feature: True})
            assert len(api.requests) == (1 if feature == stale else 0)


async def test_an_event_about_something_else_changes_nothing(
    client: PokemonClient, api: FakeAPI,
):
    await client.get_card(CARD_ID)
    for body in (
        delivery(RAW_PRICES, "other"),
        delivery(RAW_PRICES),
        delivery(RAW_PRICES.replace("pokemon", "lorcana"), EXPANSION_ID),
        delivery("pokemon.cards.created", EXPANSION_ID),
    ):
        await client.dispatch(parse_event(body))
    await client.get_card(CARD_ID, raw_prices=True)
    assert len(api.requests) == 1


async def test_a_handler_reads_the_new_price(
    client: PokemonClient, api: FakeAPI,
):
    await client.get_card(CARD_ID)
    api.served[f"/pokemon/v1/cards/{CARD_ID}"] = {**CARD, "name": "Changed"}
    names = []

    @client.event
    async def on_raw_price_update(event: Any) -> None:
        names.append((await client.get_card(CARD_ID, raw_prices=True)).name)

    await client.dispatch(parse_event(delivery(RAW_PRICES, EXPANSION_ID)))
    assert names == ["Changed"]


# ── Handlers ─────────────────────────────────────────────────────────────────

async def test_a_subclass_handles_events_with_methods(api: FakeAPI):
    class Mine(PokemonClient):
        seen: list[str] = []

        async def on_event(self, event: Any) -> None:
            self.seen.append(event.id)

    async with api.client(Mine) as client:
        await client.dispatch(parse_event(delivery()))
    assert client.seen == ["evt_1"]


async def test_a_game_client_refuses_another_game(client: PokemonClient):
    # SDK-04: this was accepted, and the handler never ran.
    async def on_event(event: Any) -> None: ...

    with pytest.raises(ValueError, match="scoped to pokemon"):
        client.event(tcg=TCG.MTG)(on_event)


async def test_a_handler_hears_only_of_its_expansions(client: PokemonClient):
    heard: list[Any] = []

    @client.event("on_price_update", expansion_ids=["me9"])
    async def watch(event: Any) -> None:
        heard.append(event.expansion_ids)

    await client.dispatch(parse_event(delivery(RAW_PRICES, "me1")))
    assert heard == []
    await client.dispatch(parse_event(delivery(RAW_PRICES, "me9", id="evt_2")))
    assert [list(ids) for ids in heard] == [["me9"]]


async def test_a_delivery_is_parsed_only_if_genuine(client: PokemonClient):
    body = delivery(id="evt_5")
    assert client.parse(body, sign(body)).id == "evt_5"
    with pytest.raises(WebhookSignatureError):
        client.parse(body, {})


# ── Listening ────────────────────────────────────────────────────────────────

def free_port() -> int:
    """Return a port nothing is listening on."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


async def test_start_listens_until_cancelled_and_then_closes(api: FakeAPI):
    port   = free_port()
    client = api.client(
        PokemonClient, plan=None, webhook={"secret": SECRET, "port": port},
    )
    ready, got = asyncio.Event(), asyncio.Event()

    @client.event
    async def on_ready() -> None:
        ready.set()

    @client.event
    async def on_price_update(event: Any) -> None:
        got.set()

    task = asyncio.create_task(client.start())
    async with asyncio.timeout(10):
        await ready.wait()
        assert api.usage_reads == 1
        body = delivery()
        head = "".join(f"{k}: {v}\r\n" for k, v in sign(body).items())
        while True:
            try:
                _, writer = await asyncio.open_connection("127.0.0.1", port)
                break
            except OSError:
                await asyncio.sleep(0.01)
        writer.write(
            f"POST /scrydex HTTP/1.1\r\n{head}"
            f"Content-Length: {len(body)}\r\n\r\n".encode() + body,
        )
        await got.wait()
        writer.close()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert client._runtime.api.closed


@pytest.mark.parametrize("webhook", [None, {}, {"secret": " "}])
async def test_start_needs_a_secret(api: FakeAPI, webhook: Any):
    client = api.client(PokemonClient, plan=None, webhook=webhook)
    with pytest.raises(ConfigError, match="webhook section with a secret"):
        await client.start()
    assert api.usage_reads == 0
    assert client._runtime.api.closed


def test_run_raises_what_start_does(
    api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    client = api.client(
        PokemonClient, plan=None, webhook={"secret": SECRET},
    )
    monkeypatch.setattr(
        api.transport, "fallback",
        lambda request: api._answer(request, 401, {"error": "Unauthorized"}),
    )
    monkeypatch.setattr(
        "scrydex.clients.base_client.setup_logging", lambda *a, **k: None,
    )
    with pytest.raises(AuthenticationError):
        client.run()


@pytest.mark.parametrize("given, level", [
    ({}, logging.INFO),
    ({"log_level": "DEBUG"}, "DEBUG"),
])
def test_run_logs_from_info_unless_told(
    api: FakeAPI, monkeypatch: pytest.MonkeyPatch, given: Any, level: Any,
):
    levels: list[Any] = []

    async def start() -> None:
        pass

    monkeypatch.setattr(
        "scrydex.clients.base_client.setup_logging",
        lambda level, **options: levels.append(level),
    )
    client = api.client(PokemonClient)
    monkeypatch.setattr(client, "start", start)
    client.run(**given)
    assert levels == [level]


async def test_an_event_of_an_unknown_game_marks_nothing_and_is_handled(
    client: PokemonClient,
):
    handled = []

    @client.event
    async def on_price_update(event: Any) -> None:
        handled.append(event.tcg)

    for name in (RAW_PRICES.replace("pokemon", "digimon"), "pokemon.x.y"):
        await client.dispatch(parse_event(delivery(name, EXPANSION_ID)))
    assert handled == [None]
    assert await client._runtime.storage.marks.last() == 0


async def test_a_client_has_one_receiver(client: PokemonClient):
    # What it has seen before is how it knows a repeat.
    assert client._events.receiver is client._events.receiver


@pytest.mark.parametrize("handled", [True, False])
async def test_listening_without_a_handler_is_worth_a_warning(
    client:      PokemonClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog:      pytest.LogCaptureFixture,
    handled:     bool,
):
    async def serve(*args: Any) -> None: ...

    async def on_event(event: Any) -> None: ...

    if handled:
        client.event(on_event)
    monkeypatch.setattr(client._events.receiver, "serve", serve)
    await client._events.serve()
    assert ("no event handlers" in caplog.text) is not handled
