"""A client: its runtime, its lifetime, and one game's methods on it."""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from scrydex import (
    AuthenticationError,
    ConfigError,
    LibraryError,
    PlanAccessError,
    PokemonClient,
    ScrydexConfig,
    UnknownPlanError,
)
from scrydex.account import Feature, Plan
from scrydex.clients import BaseClient
from scrydex.pokemon import PokemonNamespace
from scrydex.resources import Namespace

from support.cases import with_includes
from support.fake_api import USAGE_PATH, FakeAPI
from support.payloads import payload

if TYPE_CHECKING:
    from pathlib import Path


CARD = with_includes(payload("card"))


@pytest.fixture
def api() -> FakeAPI:
    return FakeAPI({f"/pokemon/v1/cards/{CARD["id"]}": CARD})


async def test_a_client_is_its_own_namespace(api: FakeAPI):
    async with api.client(PokemonClient) as client:
        assert isinstance(client, BaseClient)
        assert isinstance(client, PokemonNamespace)
        assert isinstance(await client.get_card(CARD["id"]), client.CARD_MODEL)


def test_the_runtime_and_the_namespace_share_no_name():
    shared = set(dir(BaseClient)) & set(dir(Namespace))
    assert {name for name in shared if not name.startswith("__")} == set()


async def test_entering_reads_the_plan_and_nothing_else(api: FakeAPI):
    client = api.client(PokemonClient, plan=None)
    assert client.plan is None
    async with client:
        assert client.plan is Plan.STARTER
        with pytest.raises(PlanAccessError):
            await client.require(Feature.POP_REPORTS)
    assert (api.usage_reads, api.requests) == (1, [])


async def test_a_configured_plan_is_not_read(api: FakeAPI):
    async with api.client(PokemonClient, plan="enterprise") as client:
        assert client.plan is Plan.ENTERPRISE
    assert api.usage_reads == 0


async def test_a_client_never_entered_reads_the_plan_first(api: FakeAPI):
    client = api.client(PokemonClient, plan=None)
    await client.get_card(CARD["id"])
    assert (api.usage_reads, len(api.requests)) == (1, 1)
    await client.close()


async def test_requiring_nothing_sends_nothing(api: FakeAPI):
    client = api.client(PokemonClient, plan=None)
    await client.require()
    assert api.usage_reads == 0
    await client.close()


async def test_a_client_that_cannot_open_is_closed(api: FakeAPI):
    api.served[USAGE_PATH] |= {"credits_remaining": 7_492}
    client = api.client(PokemonClient, plan=None)
    with pytest.raises(UnknownPlanError):
        async with client:
            pass
    assert client._runtime.api.closed


async def test_refused_credentials_stop_a_client_opening(
    api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        api.transport, "fallback",
        lambda request: api._answer(request, 401, {"error": "Unauthorized"}),
    )
    with pytest.raises(AuthenticationError):
        async with api.client(PokemonClient, plan=None):
            pass


async def test_a_closed_client_refuses_everything(api: FakeAPI):
    client = api.client(PokemonClient)
    await client.get_card(CARD["id"])
    await client.close()
    await client.close()
    for call in (
        client.get_card(CARD["id"]),
        anext(client.get_all_cards()),
        client.get_expansion_cards("x"),
        client.account.get_usage(),
        client.storage.stats(),
    ):
        with pytest.raises(LibraryError, match="closed"):
            await call


async def test_a_second_client_reads_what_the_first_bought(
    api: FakeAPI, tmp_path: Path,
):
    storage = {"db_path": tmp_path / "test.db"}
    for _ in range(2):
        async with api.client(PokemonClient, storage=storage) as client:
            await client.get_card(CARD["id"], graded_prices=True)
    assert len(api.requests) == 1


async def test_disabled_storage_writes_no_file(
    api: FakeAPI, private_home: Path,
):
    async with api.client(PokemonClient) as client:
        for _ in range(2):
            await client.get_card(CARD["id"])
    assert len(api.requests) == 1
    assert list(private_home.rglob("*.db")) == []


def test_missing_credentials_are_refused():
    with pytest.raises(ConfigError, match="api_key"):
        PokemonClient(ScrydexConfig(storage={"enabled": False}))


async def test_a_closed_client_cannot_listen(api: FakeAPI):
    client = api.client(PokemonClient, webhook={"secret": "s"})
    await client.close()
    with pytest.raises(LibraryError, match="closed"):
        await client.start()


async def test_a_repeated_search_is_free_within_endpoint_ttl(
    api: FakeAPI, tmp_path: Path,
):
    api.served["/pokemon/v1/cards"] = [CARD]
    for name, ttl, bought in (("a", None, 1), ("b", 1e-6, 2)):
        storage = {"db_path": tmp_path / f"{name}.db", "endpoint_ttl": ttl}
        api.requests.clear()
        async with api.client(PokemonClient, storage=storage) as client:
            for _ in range(2):
                await client.search_cards(name="x", local=False).to_list()
        assert len(api.requests) == bought


async def test_the_configured_cap_prunes_on_opening(
    api: FakeAPI, tmp_path: Path,
):
    api.served["/pokemon/v1/cards"] = [CARD]
    storage = {"db_path": tmp_path / "test.db"}
    async with api.client(PokemonClient, storage=storage) as client:
        await client.search_cards(name="x", local=False).to_list()
        assert (await client.storage.stats()).responses[0] == 1
    storage["max_response_bytes"] = 1
    async with api.client(PokemonClient, storage=storage) as client:
        assert (await client.storage.stats()).responses[0] == 0
