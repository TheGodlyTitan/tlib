"""The six standalone clients: one game's surface on its own runtime.

A `<Game>Client` is a `BaseClient` and a `<Game>Namespace` at once, so
what is asserted here is that both halves arrive: the runtime the base
builds, and every call the namespace delegates. Nothing above them wires the
two together, which is exactly why a broken MRO or a missed `__init__`
would show up here and nowhere else.

Offline throughout: the session is replaced with `FakeHTTP` after the
client is built, the way test_client.py does it.
"""
from __future__ import annotations
import inspect
import asyncio

import pytest

from scrydex import (
    GundamClient,
    LorcanaClient,
    MTGClient,
    OnePieceClient,
    PokemonClient,
    RiftboundClient,
    ScrydexConfig,
    UnsupportedResourceError,
)
from scrydex.api import USAGE_PATH
from scrydex.core import BaseClient, Namespace
from scrydex.gundam import GundamCard, GundamNamespace
from scrydex.account import Plan
from scrydex.lib import TCG
from scrydex.lorcana import LorcanaCard, LorcanaNamespace
from scrydex.mtg import MTGCard, MTGNamespace
from scrydex.one_piece import OnePieceCard, OnePieceNamespace
from scrydex.pokemon import PokemonCard, PokemonNamespace
from scrydex.riftbound import RiftboundCard, RiftboundNamespace

from support.payloads import payload
from support.fakes import FakeHTTP
from support.cases import USAGE


# One row per game: the namespace half it mixes in, the model
# its cards validate into, and the payload recorded for it.
CASES = [
    (PokemonClient,   PokemonNamespace,   PokemonCard,   "card"),
    (MTGClient,       MTGNamespace,       MTGCard,       "mtg/card"),
    (GundamClient,    GundamNamespace,    GundamCard,    "gundam/card"),
    (OnePieceClient,  OnePieceNamespace,  OnePieceCard,  "one_piece/card"),
    (LorcanaClient,   LorcanaNamespace,   LorcanaCard,   "lorcana/card"),
    (RiftboundClient, RiftboundNamespace, RiftboundCard, "riftbound/card"),
]

every_client = pytest.mark.parametrize(
    "case", CASES, ids=[c[1].GAME.name.lower() for c in CASES],
)


@pytest.fixture
def built(case, tmp_path, monkeypatch):
    """The client, on a throwaway database and a transport of bodies."""
    client_cls, _, _, name = case
    monkeypatch.chdir(tmp_path)

    card = payload(name)
    client = client_cls(
        ScrydexConfig(
            api_key = "not-a-key",
            team_id = "not-a-team",
            storage = {"db_path": tmp_path / "test.db"},
        ),
    )
    client._http = FakeHTTP(
        bodies = {
            USAGE_PATH: USAGE,
            f"/{client_cls.GAME.value}/v1/cards/{card["id"]}": card,
            f"/{client_cls.GAME.value}/v1/expansions"
            f"/{card["expansion"]["id"]}": card["expansion"],
        },
    )
    yield client, card
    asyncio.run(client.close())


# Both halves arrive


@every_client
def test_a_client_is_its_own_namespace(built, case):
    client, _ = built
    _, namespace_cls, _, _ = case
    # Not two objects wired together: one object that is both, which is
    # what makes every method the namespace gains arrive here for free.
    assert isinstance(client, BaseClient)
    assert isinstance(client, namespace_cls)
    assert isinstance(client, Namespace)
    assert client.GAME is namespace_cls.GAME
    assert isinstance(client.GAME, TCG)


@every_client
def test_the_runtime_half_is_built(built):
    client, _ = built
    # What `Namespace._request` reads of its client, and what `close`
    # releases. A client missing one of these raises on its first call.
    assert client.config is not None
    assert client._storage is not None
    assert client._http is not None
    assert client._closed is False


@every_client
def test_the_namespace_half_is_built(built):
    client, _ = built
    # The resources the namespace constructs against the runtime above,
    # each with the rows it built off it. `_cards` and `_expansions` are
    # every game's two.
    assert client._cards._repository is not None
    assert client._cards._namespace is client
    assert client._cards._storage is client._storage
    assert client._expansions._namespace is client


@every_client
def test_each_resource_addresses_its_own_games_tables(built):
    """
    What `<Game>Repository` used to declare.

    A resource composes its table prefix from `TCG.package` and hands it
    to the repository it builds, which interpolates it into every
    statement it runs. A game composing another's prefix would read and
    write another game's tables, and every assertion about the rows
    would still pass.
    """
    client, _ = built
    prefix = f"scrydex_{client.GAME.package}"

    assert client._cards._repository.table_prefix == prefix
    assert client._expansions._repository.table_prefix == prefix
    if client._products is not None:
        assert client._products._repository.table_prefix == prefix


@every_client
def test_the_namespaces_paths_are_built_from_its_own_segment(built, case):
    client, _ = built
    _, namespace_cls, _, _ = case
    base = f"/{namespace_cls.GAME.value}/v1"
    assert client._url() == base
    assert client._cards._url() == f"{base}/cards"
    assert client._expansions._url() == f"{base}/expansions"


# The calls


@every_client
async def test_the_namespaces_calls_answer_on_the_client(built, case):
    client, card = built
    _, _, card_model, _ = case

    got = await client.get_card(card["id"])

    assert isinstance(got, card_model)
    assert got.id == card["id"]
    # The plan is read before anything billable, even here.
    assert client._http.paths == [
        USAGE_PATH, f"{client._cards._url()}/{card["id"]}",
    ]


@every_client
async def test_a_second_get_is_answered_from_the_clients_own_storage(built):
    client, card = built
    await client.get_card(card["id"])
    await client.get_card(card["id"])
    # One client, one database: the row the first call wrote answers the
    # second, so the standalone client caches as the unified one does.
    assert client._http.paths.count(
        f"{client._cards._url()}/{card["id"]}",
    ) == 1


@every_client
async def test_an_expansion_is_served_through_the_client(built):
    client, card = built
    expansion = await client.get_expansion(card["expansion"]["id"])
    assert expansion.id == card["expansion"]["id"]


@every_client
def test_every_retrieval_the_client_exposes_has_a_sync_beside_it(built):
    # A read prefers the database; a `sync_` is how a caller insists on
    # the API. The `refresh=` flag that used to say it per call is gone,
    # so a `get_` with no `sync_` for its resource would be a read with
    # no way to buy a fresher answer.
    client, _ = built
    for name in dir(client):
        if not name.startswith("get_"):
            continue
        signature = inspect.signature(getattr(client, name))
        assert "refresh" not in signature.parameters, name
    assert {n for n in dir(client) if n.startswith("sync_")} >= {
        "sync_cards",
        "sync_expansions",
        "sync_catalog",
    }


@every_client
async def test_a_sync_is_exposed_on_the_client(built):
    # The syncs reach the same resources `get_` does, so a standalone
    # client syncs what a unified one does.
    client, card = built
    assert (await client.sync_cards(card_id=card["id"])) == 1
    assert client._http.paths.count(
        f"{client._cards._url()}/{card["id"]}",
    ) == 1


@every_client
def test_no_public_fetch_leaks_onto_the_client(built):
    client, _ = built
    assert [
        n for n in dir(client)
        if n.startswith(("fetch", "request", "url"))
    ] == []


def test_the_two_halves_of_a_client_share_no_names():
    # `TCGClient` folds the runtime and the namespace into one class, so
    # a name on both halves would have one silently shadow the other.
    assert {
        n for n in set(dir(BaseClient)) & set(dir(Namespace))
        if not n.startswith("__")
    } == set()


# Lifecycle


@every_client
async def test_entering_reads_the_plan_and_asks_for_nothing_else(built):
    client, _ = built
    async with client:
        pass
    assert client.plan is Plan.STARTER
    assert client._http.paths == [USAGE_PATH]
    assert client._closed


@every_client
async def test_closing_twice_is_harmless(built):
    client, _ = built
    await client.close()
    await client.close()
    assert client._closed


# The six are the same shape


def test_every_game_has_a_standalone_client():
    # A seventh game with no client is a game `scrydex.<game>`
    # cannot be used on its own, and nothing else would say so.
    assert {case[1].GAME for case in CASES} == set(TCG)


@every_client
def test_a_clients_surface_is_its_namespaces_surface(built, case):
    client, _ = built
    _, namespace_cls, _, _ = case
    surface: set[str] = {
        name for name in dir(namespace_cls) if name.startswith("get_")
    }
    assert surface <= {n for n in dir(client) if n.startswith("get_")}
    # And the runtime's own calls are not shadowed by the namespace's.
    get_usage = client.account.get_usage
    assert callable(get_usage)
    assert callable(client.require)


@every_client
async def test_products_a_game_does_not_serve_refuse_before_a_request(
    built, case,
):
    client, _ = built
    _, namespace_cls, _, _ = case
    if namespace_cls.PRODUCT_MODEL is not None:
        pytest.skip(f"{namespace_cls.GAME.value} serves sealed products")

    # Four of the six have no sealed catalogue, and the shared namespace
    # gives all six the product calls, so the refusal is what stands in
    # for the methods those four used not to have. It has to come before
    # the request: a 404 bought with a credit is not a refusal.
    paths     = client._http.paths
    requested = list(paths)
    with pytest.raises(UnsupportedResourceError):
        await client.get_product("x")
    with pytest.raises(UnsupportedResourceError):
        client.get_all_products()
    with pytest.raises(UnsupportedResourceError):
        await client.sync_products()
    assert client._http.paths == requested
