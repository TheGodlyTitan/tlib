"""Run every example, and every sample in the docs, against a fake API, so a
renamed call fails a test.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from importlib.util import module_from_spec, spec_from_file_location
from inspect import iscoroutine
from pathlib import Path
import asyncio
import logging
import ast
import re

from endpoint import Response
import pytest

from scrydex.events import WebhookReceiver
from scrydex.clients import BaseClient
from scrydex import (
    Scrydex,
    ScrydexConfig,
    AuthorizationError,
    ConnectionFailedError,
    CreditCapError,
    Plan,
    PlanAccessError,
    ServerError,
)

from support.deliveries import (
    GRADED_PRICES,
    POP_REPORTS,
    RAW_PRICES,
    SECRET,
    delivery,
    sign,
)
from support.fake_api import FakeAPI, USAGE_PATH
from support.scripted import SENTINEL
from support.cases import with_includes
from support.payloads import payload

if TYPE_CHECKING:
    from types import ModuleType


PROJECT  = Path(__file__).parents[2]
EXAMPLES = PROJECT / "examples"
PAGES    = [PROJECT / "README.md", *sorted((PROJECT / "docs").glob("*.md"))]
SAMPLE   = re.compile(r"```python\n(.*?)```", re.DOTALL)

# Each script, and a billed path it cannot work without.
SCRIPTS = {
    "01_configuration":   None,
    "02_retrieving_data": "/pokemon/v1/cards/me2-125",
    "03_search_queries":  "/magicthegathering/v1/expansions",
    "04_error_handling":  "/pokemon/v1/cards/not-a-card",
    "05_game_clients":    "/lorcana/v1/cards/HYPC-1",
    "06_syncing_data":    "/pokemon/v1/ja/expansions",
    "07_market_listings": "/pokemon/v1/cards/base1-4/listings",
    "08_local_client":    None,
    "09_type_library":    "/riftbound/v1/cards/RAD-71",
    "10_base_models":     "/lorcana/v1/cards/HYPC-1",
    "11_logging":         "/pokemon/v1/cards/base1-4",
    "12_usage_checking":  None,
    "13_webhook_events":  None,
}


def card(recorded: str, card_id: str, expansion_id: str) -> dict[str, Any]:
    """Return a recorded card under the IDs an example asks for."""
    record = with_includes(payload(recorded))
    return {
        **record,
        "id":        card_id,
        "expansion": {**record["expansion"], "id": expansion_id},
    }


def served() -> dict[str, Any]:
    """Return what the fake API serves to the examples."""
    charizard = card("card", "base1-4", "base1")
    newer     = card("card", "me2-125", "me2")
    lorcana   = card("lorcana/card", "HYPC-1", "HYPC")
    gundam    = card("gundam/card", "EB01-001", "EB01")
    riftbound = card("riftbound/card", "RAD-71", "RAD")
    mtg       = card("mtg/card", "KTK-214", "KTK")["expansion"]
    product   = {**payload("product"), "expansion": charizard["expansion"]}
    pokemon   = "/pokemon/v1"
    usage     = {**payload("usage"), "credits_remaining": 49_992}
    return {
        USAGE_PATH:                                usage,
        f"{pokemon}/cards":                        [charizard],
        f"{pokemon}/cards/base1-4":                charizard,
        f"{pokemon}/cards/me2-125":                newer,
        f"{pokemon}/cards/base1-4/listings":       [payload("listing")],
        f"{pokemon}/expansions":                   [newer["expansion"]],
        f"{pokemon}/expansions/base1":             charizard["expansion"],
        f"{pokemon}/expansions/base1/cards":       [charizard],
        f"{pokemon}/expansions/base1/sealed":      [product],
        f"{pokemon}/sealed":                       [product],
        f"{pokemon}/ja/cards":                     [newer],
        f"{pokemon}/ja/expansions":                [newer["expansion"]],
        "/magicthegathering/v1/expansions":        [mtg],
        "/lorcana/v1/cards/HYPC-1":                lorcana,
        "/gundam/v1/cards/EB01-001":               gundam,
        "/riftbound/v1/cards/RAD-71":              riftbound,
    }


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> FakeAPI:
    """Send every client an example builds to a fake API."""
    fake     = FakeAPI(served())
    original = BaseClient.__init__

    def init(self, config=None, *, transport=None):
        original(self, config, transport=transport or fake.transport)

    monkeypatch.setattr(BaseClient, "__init__", init)
    monkeypatch.setenv("SCRYDEX_API_KEY", SENTINEL)
    monkeypatch.setenv("SCRYDEX_TEAM_ID", "team-1")
    monkeypatch.setenv("SCRYDEX_WEBHOOK_SECRET", SECRET)
    return fake


@pytest.fixture(autouse=True)
def restore_logging():
    """Undo what an example sets up."""
    loggers = [logging.getLogger(), logging.getLogger("scrydex")]
    saved   = [(x.handlers[:], x.level, x.propagate) for x in loggers]
    yield
    for logger, (handlers, level, propagate) in zip(loggers, saved):
        logger.handlers[:] = handlers
        logger.setLevel(level)
        logger.propagate = propagate


def load(name: str) -> ModuleType:
    """Import an example, whose name starts with a digit."""
    spec = spec_from_file_location(f"example_{name}", EXAMPLES / f"{name}.py")
    assert spec and spec.loader
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_example_is_checked():
    assert sorted(SCRIPTS) == sorted(p.stem for p in EXAMPLES.glob("*.py"))


@pytest.mark.parametrize("name", [n for n in SCRIPTS if not n.startswith("13")])
async def test_example_runs(name: str, api: FakeAPI, capsys):
    if name == "08_local_client":
        await load("02_retrieving_data").main()
        del api.requests[:]
        capsys.readouterr()

    await load(name).main()

    path = SCRIPTS[name]
    if path is not None:
        assert path in api.paths
    if name == "08_local_client":
        assert api.paths == []
        assert "was stored at" in capsys.readouterr().out


async def test_the_error_example_reports_a_missing_card(api: FakeAPI, capsys):
    await load("04_error_handling").main()
    assert "No cards with ID not-a-card" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("error", "said"),
    (
        (PlanAccessError(("pop_reports",), Plan.STARTER), "starter plan lacks"),
        (CreditCapError("/p", "cap"), "credit cap is reached"),
        (AuthorizationError("/p", "no"), "Refused: no"),
        (ConnectionFailedError("/p", "lost"), "No response for /p: lost"),
        (ServerError("/p", 500, "boom"), "failed with status 500"),
    ),
)
async def test_the_error_example_names_each_failure(
    error: Exception, said: str, capsys,
):
    class Cards:
        async def get_card(self, card_id: str, **options: Any) -> None:
            raise error

    class Client:
        pokemon = Cards()

    await load("04_error_handling").look_up(Client(), "base1-4")
    assert said in capsys.readouterr().out


@pytest.mark.parametrize(
    ("status", "said"),
    ((401, "Check the API key"), (500, "ServerError")),
)
async def test_the_error_example_reports_a_failed_start(
    status: int, said: str, api: FakeAPI, monkeypatch, capsys,
):
    api.served[USAGE_PATH] = payload("usage")

    def refuse(request):
        return api._answer(request, status, {"error": "no"})

    monkeypatch.setattr(api.transport, "fallback", refuse)
    await load("04_error_handling").main()
    assert said in capsys.readouterr().out


async def test_the_local_example_reports_a_missing_card(api: FakeAPI, capsys):
    await load("05_game_clients").main()
    await load("08_local_client").main()
    assert "me2-125 is not stored" in capsys.readouterr().out


async def test_the_configuration_example_writes_no_secret(api: FakeAPI):
    await load("01_configuration").main()
    assert SENTINEL not in Path("scrydex.json").read_text(encoding="utf-8")


async def test_webhook_handlers_run_on_deliveries(api: FakeAPI, caplog):
    caplog.set_level(logging.INFO, "scrydex")
    example = load("13_webhook_events")
    client  = example.build_client()
    async with client:
        for number, name in enumerate((RAW_PRICES, GRADED_PRICES, POP_REPORTS)):
            body = delivery(name, "base1", id=f"evt_{number}")
            assert await example.handle_delivery(client, body, sign(body)) == 200
        body = delivery()
        assert await example.handle_delivery(client, body, {}) == 401
        assert await example.handle_delivery(client, b"{}", sign(b"{}")) == 400

    assert api.paths == ["/pokemon/v1/expansions/base1/cards"]
    for text in (
        "graded prices changed",
        "prices changed (raw)",
        "read 1 population reports again",
        f"event {POP_REPORTS}",
    ):
        assert text in caplog.text
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


async def test_the_price_watcher_buys_the_new_prices(api: FakeAPI, caplog):
    example = load("13_webhook_events")
    async with example.PriceWatcher(example.ScrydexConfig(webhook={})) as client:
        body = delivery(RAW_PRICES, "base1")
        await client.dispatch(client.parse(body, sign(body)))

    assert api.paths == ["/pokemon/v1/expansions/base1/cards"]
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_the_webhook_example_listens(api: FakeAPI, monkeypatch, capsys):
    opened = []

    async def serve(self, host, port, ready=None):
        opened.append((host, port))
        await ready()

    monkeypatch.setattr(WebhookReceiver, "serve", serve)
    load("13_webhook_events").main()
    assert opened == [("127.0.0.1", 8080)]
    assert "listening" in capsys.readouterr().err


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.stem)
async def test_the_samples_of_a_page_run(page: Path, api: FakeAPI, monkeypatch):
    def answer(request):
        if request.url.startswith("https://images.scrydex.com/"):
            return Response(200, {"Content-Type": "image/png"}, b"png", request)
        return api(request)

    monkeypatch.setattr(api.transport, "fallback", answer)
    # What the pages say they assume, and one namespace for each page.
    client = Scrydex(ScrydexConfig(webhook={}, plan="growth"))
    names  = {"client": client, "asyncio": asyncio}
    try:
        # A local client needs a database, with this card in it.
        await client.pokemon.get_card("base1-4")
        for sample in SAMPLE.findall(page.read_text(encoding="utf-8")):
            # A loop is already running.
            sample = sample.replace("asyncio.run(main())", "await main()")
            code   = compile(
                sample, page.name, "exec", ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
            )
            running = eval(code, names)
            if iscoroutine(running):
                await running
    finally:
        await client.close()
        await names["client"].close()
