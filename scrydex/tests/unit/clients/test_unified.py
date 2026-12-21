"""The two multi-game clients: six namespaces over one runtime.

`Scrydex` and `LocalScrydex` each attach the same six namespaces, in six
lines written out twice rather than shared -- `LocalScrydex` says so, and
notes that a seventh game has to be added in both places. So what is
asserted here is that the two blocks agree, that the six namespaces are
one client's and not six clients', and that closing the one releases the
one session and the one connection.

It is also where the guarantee in `docs/_reference/clients.md`
("Namespaces") is held: `client.pokemon` and a `PokemonClient` expose the
same resource objects with the same methods. That document states a test
asserts it; this is that test. `test_tcg_clients.py` covers the
standalone side on its own.

Offline throughout: the session is replaced with `FakeHTTP` after the
client is built, the way core/test_client.py does it.
"""
from __future__ import annotations
import asyncio

import pytest

from scrydex import (
    GundamClient,
    LocalScrydex,
    LorcanaClient,
    MTGClient,
    OnePieceClient,
    PokemonClient,
    RiftboundClient,
    Scrydex,
    ScrydexConfig,
    ScrydexStorage,
)
from scrydex.api import USAGE_PATH
from scrydex.core import Namespace
from scrydex.lib import TCG

from support.payloads import payload
from support.fakes import FakeHTTP
from support.cases import USAGE


# `TCG.package` is the attribute each namespace is attached under, for
# all six -- `one_piece` and `mtg` included. Deriving it rather than
# listing it is what makes a seventh game reach these tests.
NAMESPACES = [
    pytest.param(tcg, id=tcg.package) for tcg in TCG
]

STANDALONE = {
    TCG.POKEMON:   PokemonClient,
    TCG.MTG:       MTGClient,
    TCG.GUNDAM:    GundamClient,
    TCG.ONE_PIECE: OnePieceClient,
    TCG.LORCANA:   LorcanaClient,
    TCG.RIFTBOUND: RiftboundClient,
}

POKEMON_CARD = payload("card")
MTG_CARD     = payload("mtg/card")


@pytest.fixture
def unified(db_path, tmp_path, monkeypatch):
    """One `Scrydex` on a throwaway database and a transport of bodies."""
    monkeypatch.chdir(tmp_path)
    client = Scrydex(
        ScrydexConfig(
            api_key = "not-a-key",
            team_id = "not-a-team",
            storage = {"db_path": db_path},
        ),
    )
    client._http = FakeHTTP(
        bodies = {
            USAGE_PATH: USAGE,
            f"/pokemon/v1/cards/{POKEMON_CARD["id"]}": POKEMON_CARD,
            f"/magicthegathering/v1/cards/{MTG_CARD["id"]}": MTG_CARD,
        },
    )
    yield client
    asyncio.run(client.close())


@pytest.fixture
def local(db_path):
    """A `LocalScrydex` on an empty database -- a missing one is refused."""
    path = db_path

    async def make() -> None:
        store = ScrydexStorage(path)
        await store.connection()
        await store.close()

    asyncio.run(make())
    client = LocalScrydex(ScrydexConfig(storage={"db_path": path}))
    yield client
    asyncio.run(client.close())


# Every game is attached


@pytest.mark.parametrize("tcg", NAMESPACES)
def test_every_game_is_attached_to_the_unified_client(unified, tcg):
    namespace = getattr(unified, tcg.package)
    assert isinstance(namespace, Namespace)
    assert namespace.GAME is tcg


@pytest.mark.parametrize("tcg", NAMESPACES)
def test_every_game_is_attached_to_the_local_client(local, tcg):
    namespace = getattr(local, tcg.package)
    assert isinstance(namespace, Namespace)
    assert namespace.GAME is tcg


def test_the_two_clients_attach_the_same_six_classes(unified, local):
    # The six lines are written out in both `Scrydex.__init__` and
    # `LocalScrydex.__init__`, which is the duplication its own
    # `ponytail:` note records. This is what fails if one of the two is
    # changed and the other is not.
    assert [type(getattr(unified, d.package)) for d in TCG] == [
        type(getattr(local, d.package)) for d in TCG
    ]


def test_the_two_clients_set_the_same_attributes(unified, local):
    # The half that had already drifted, back when
    # `LocalScrydex.__init__` was a copy of `BaseClient`'s body:
    # `_events` and `_receiver` were missing from the copy and nothing
    # failed, because every method that reads either one guards on
    # `_http` first. Both now go through the one constructor and the
    # three hooks in `local.py` are the only difference, so this holds
    # by construction -- and is what fails if a fourth difference is
    # ever written as a copy instead.
    assert set(vars(unified)) == set(vars(local))


# One runtime, six namespaces


@pytest.mark.parametrize("tcg", NAMESPACES)
def test_a_namespace_is_the_clients_own(unified, tcg):
    # Not a client of its own: the namespace reads its session, its
    # storage and its config off the client it was built against, which
    # is what makes six namespaces cost one connection.
    assert getattr(unified, tcg.package)._client is unified


def test_one_session_and_one_storage_serve_all_six(unified):
    clients = {getattr(unified, d.package)._client for d in TCG}
    assert len(clients) == 1
    sessions = {id(c._http) for c in clients}
    storages = {id(c._storage) for c in clients}
    assert len(sessions) == len(storages) == 1


async def test_two_namespaces_write_into_the_one_database(unified):
    # The observable form of the claim above: two games fetched through
    # two namespaces, and both rows in the one file the client owns.
    await unified.pokemon.get_card(POKEMON_CARD["id"])
    await unified.mtg.get_card(MTG_CARD["id"])

    stats = await unified.storage.stats()
    rows  = {table: held[0] for table, held in stats.entities.items() if held[0]}
    assert rows == {
        "scrydex_pokemon_cards":     1,
        "scrydex_pokemon_expansions": 1,
        "scrydex_mtg_cards":         1,
        "scrydex_mtg_expansions":    1,
    }
    # And one session carried both, having read the plan once.
    assert unified._http.paths == [
        USAGE_PATH,
        f"/pokemon/v1/cards/{POKEMON_CARD["id"]}",
        f"/magicthegathering/v1/cards/{MTG_CARD["id"]}",
    ]


# Lifecycle


async def test_entering_reads_the_plan_once_for_all_six(unified):
    async with unified:
        pass
    assert unified._http.paths == [USAGE_PATH]
    assert unified._closed


async def test_closing_releases_the_session_and_the_connection(unified):
    await unified.pokemon.get_card(POKEMON_CARD["id"])
    assert unified._storage._conn is not None

    await unified.close()

    assert unified._closed
    assert unified._storage._conn is None
    assert unified._http.closed


async def test_closing_the_local_client_releases_its_connection(local):
    await local._storage.connection()
    await local.close()
    assert local._closed
    assert local._storage._conn is None


# The documented guarantee


@pytest.mark.parametrize("tcg", NAMESPACES)
def test_a_namespace_answers_the_same_calls_as_its_standalone_client(
    unified, tcg, tmp_path, monkeypatch,
):
    monkeypatch.chdir(tmp_path)
    standalone = STANDALONE[tcg](
        ScrydexConfig(
            api_key = "not-a-key",
            team_id = "not-a-team",
            storage = {"db_path": tmp_path / f"{tcg.package}.db"},
        ),
    )
    try:
        namespace = getattr(unified, tcg.package)
        # The same class, so every call the namespace gains arrives on both
        # at once and neither can grow one the other has not.
        assert isinstance(standalone, type(namespace))
        assert {n for n in dir(standalone) if n.startswith("get_")} == {
            n for n in dir(namespace) if n.startswith("get_")
        }
    finally:
        asyncio.run(standalone.close())
