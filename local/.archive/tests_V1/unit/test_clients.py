"""Construction and lifecycle. docs/reference/clients.md "Lifecycle".

The property every test here defends is that building a client is free and
silent: no socket, no file, no credit. Everything that performs I/O happens
on entering the context or on the first request.
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from scrydex_v1 import AbstractClient, DomainClient, PokemonClient, errors
from scrydex_v1.cache import CacheConfig, CacheManager
from scrydex_v1.pokemon.resources import PokemonCardsResource

# Same directory, imported by name: pytest prepends it to sys.path, and
# one recorded account response is enough for both modules.
from archive.tests.unit.test_resources import SENTINEL, USAGE

pytestmark = pytest.mark.anyio


@pytest.fixture
def build(mock_api, tmp_path: Path):
    """A client whose cache database does not exist yet, so a test can see
    whether constructing one created it."""

    def factory(*script, **overrides):
        transport = mock_api(httpx.Response(200, json=USAGE), *script)
        path = tmp_path / "cache" / "scrydex.db"
        client = PokemonClient(
            SENTINEL,
            "team-1",
            plan="starter",
            cache=CacheConfig(path=path),
            transport=transport,
            **overrides,
        )
        return client, transport, path

    return factory


# --- Construction -----------------------------------------------------------


def test_construction_performs_no_io(build) -> None:
    client, transport, path = build()
    assert transport.requests == []
    assert not path.exists()
    assert not path.parent.exists()


def test_the_infrastructure_is_built_once_and_shared(build) -> None:
    client, _, _ = build()
    assert isinstance(client.cache, CacheManager)
    assert isinstance(client.cards, PokemonCardsResource)
    # One transport, one cache, one usage manager, all held by the client
    # and handed to the resource rather than rebuilt per request.
    assert client.cards._http is client._http


def test_the_hierarchy_is_the_documented_one() -> None:
    assert issubclass(PokemonClient, DomainClient)
    assert issubclass(DomainClient, AbstractClient)
    assert PokemonClient.domain == "pokemon"


def test_an_abstract_client_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        AbstractClient("k", "t")
    with pytest.raises(TypeError):
        DomainClient("k", "t")


def test_a_missing_credential_is_a_config_error(monkeypatch) -> None:
    monkeypatch.delenv("SCRYDEX_API_KEY", raising=False)
    monkeypatch.setattr(
        "scrydex.config.ScrydexConfig.resolve",
        classmethod(lambda cls, **_: (_ for _ in ()).throw(errors.ConfigError("x"))),
    )
    with pytest.raises(errors.ConfigError):
        PokemonClient()


def test_the_client_exposes_the_four_pokemon_resources(build) -> None:
    """Every Pokémon endpoint the plan can reach, and nothing beyond it.

    ``price_history`` is the one absence, and it is a decision rather than
    an omission: the endpoint needs Growth (D-12).
    """
    client, _, _ = build()
    resources = {name for name in vars(client) if not name.startswith("_")}
    assert resources == {"cards", "expansions", "sealed", "listings"}


# --- Lifecycle --------------------------------------------------------------


async def test_entering_the_context_synchronises_usage_once(build) -> None:
    client, transport, _ = build()
    async with client:
        pass
    assert [request.url.path for request in transport.requests] == [
        "/account/v1/usage"
    ]


async def test_close_is_idempotent(build) -> None:
    client, _, _ = build()
    await client.close()
    await client.close()


async def test_close_releases_the_transport_and_the_cache(build) -> None:
    client, transport, path = build()
    async with client:
        await client.cards.get("sv1-1", fallback=False)
    assert path.exists()
    assert client._http._client.is_closed
    assert client._cache._connection is None


async def test_a_call_after_close_raises(build) -> None:
    """Nothing reconnects, and each stratum refuses in its own voice.

    ``get()`` reaches the cache first and the cache is closed; ``fetch()``
    skips the cache, so the usage manager gets there first and fails closed
    on a transport it cannot read the account through.
    """
    client, _, _ = build()
    await client.close()
    with pytest.raises(errors.CacheError):
        await client.cards.get("sv1-1")
    with pytest.raises(errors.UsageError):
        await client.cards.fetch("sv1-1")


async def test_the_context_manager_closes_on_the_way_out(build) -> None:
    client, _, _ = build()
    async with client as entered:
        assert entered is client
    assert client._closed


# --- Account-level operations ------------------------------------------------


async def test_usage_reads_the_account_live(build) -> None:
    client, transport, _ = build(httpx.Response(200, json=USAGE))
    async with client:
        info = await client.usage()

    assert info.allowance == 5_000
    # Entering the context read it once; usage() is documented never to be
    # served from a cache, so it read it again.
    assert len(transport.requests) == 2


async def test_the_usage_report_names_no_credential(build) -> None:
    client, _, _ = build()
    async with client:
        report = client.usage_report()

    assert SENTINEL not in report
    assert "team-1" not in report
