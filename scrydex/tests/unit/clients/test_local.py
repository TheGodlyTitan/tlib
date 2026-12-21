"""`LocalScrydex`: the database is the whole world.

Offline by construction -- there is no session to block. What is asserted
here is the three things that make the client worth having: a stored
record answers, one that is not stored is finally not found rather than
fetched, and a database that is not there is refused before a client
exists at all.
"""
from __future__ import annotations
import asyncio

import pytest

from scrydex import (
    ScrydexConfig,
    LocalScrydex,
    LocalOnlyError,
    NotFoundError,
    ScrydexStorage,
    StorageError,
    ConfigError,
)
from scrydex.pokemon import PokemonCard
from scrydex.storage import CardRepository

from support.payloads import payload, stamped


CARD = stamped(payload("card"))

EXPANSION_ID = CARD["expansion"]["id"]


@pytest.fixture
def db(db_path):
    """A database holding one card, closed before the client opens it."""
    path = db_path

    async def seed() -> None:
        storage = ScrydexStorage(path)
        repo = CardRepository(
            storage.connection, "scrydex_pokemon", PokemonCard,
        )
        async with storage.transaction():
            await repo.upsert_card(CARD)
        await storage.close()

    asyncio.run(seed())
    return path


@pytest.fixture
def client(db):
    client = LocalScrydex(ScrydexConfig(storage={"db_path": db}))
    yield client
    asyncio.run(client.close())


# What it serves


async def test_a_stored_card_is_served(client):
    assert await client.pokemon.get_card(CARD["id"]) == (
        PokemonCard.model_validate(CARD)
    )


async def test_a_card_that_is_not_stored_is_not_found(client):
    with pytest.raises(NotFoundError) as caught:
        await client.pokemon.get_card("base1-4")

    assert caught.value.id == "base1-4"
    assert caught.value.tcg == "pokemon"


async def test_an_expansion_rides_along_with_its_card(client):
    expansion = await client.pokemon.get_expansion(EXPANSION_ID)
    assert expansion.id == EXPANSION_ID


async def test_a_collection_answers_with_what_is_held(client):
    # No coverage row was ever written, and on a local client that is not
    # what makes a collection short: nothing can be swept into it, so the
    # one stored card is the whole of it.
    held = [card async for card in client.pokemon.get_all_cards()]
    assert [card.id for card in held] == [CARD["id"]]


# What it refuses


async def test_a_sync_cannot_be_served(client):
    # A local client has the database a sync needs and not the API it
    # buys from, so the refusal is `LocalOnlyError` and not
    # `StorageRequiredError`. Every one refuses where the request would
    # have been sent.
    for call in (
        lambda: client.pokemon.sync_cards(card_id=CARD["id"]),
        lambda: client.pokemon.sync_cards(
            expansion_id=CARD["expansion"]["id"],
        ),
        lambda: client.pokemon.sync_cards(),
        lambda: client.pokemon.sync_expansions(
            expansion_id=CARD["expansion"]["id"],
        ),
        lambda: client.pokemon.sync_expansions(),
        lambda: client.pokemon.sync_catalog(),
        lambda: client.pokemon.sync_products(),
        lambda: client.pokemon.discover_listings(card_id=CARD["id"]),
    ):
        with pytest.raises(LocalOnlyError):
            await call()


async def test_a_listing_refresh_is_a_no_op_with_no_snapshots(client):
    # Nothing stored is nothing to replay, so this never reaches the
    # API and never raises -- the one sync-shaped call a local client
    # can answer, by answering zero.
    assert (await client.pokemon.refresh_listings()) == 0


async def test_usage_cannot_be_served(client):
    with pytest.raises(LocalOnlyError):
        await client.account.get_usage()


def test_a_missing_database_is_refused(tmp_path):
    # The configuration holds a path either client may use; this client
    # is what requires one with a database behind it.
    with pytest.raises(StorageError, match="no database at"):
        LocalScrydex(ScrydexConfig(storage={"db_path": tmp_path / "no.db"}))


def test_a_configuration_asking_for_no_database_is_refused(tmp_path):
    # `enabled=False` is a legal ask of a `Scrydex`, which buys what it
    # cannot find. There is nothing for this client to serve.
    with pytest.raises(ConfigError, match="storage.enabled is false"):
        LocalScrydex(ScrydexConfig(storage={"enabled": False}))


def test_credentials_are_carried_but_never_required(db):
    # The point of one configuration for both clients: the half this
    # client does not use is neither read nor missed.
    config = ScrydexConfig(
        api_key="k", team_id="t", storage={"db_path": db},
    )
    client = LocalScrydex(config)
    try:
        assert client._http is None
    finally:
        asyncio.run(client.close())


def test_a_client_built_with_no_config_reads_the_default_database(
    db, monkeypatch,
):
    # `_default_config` is one of the three hooks `LocalScrydex`
    # overrides, and the only one a test has to ask for by name: the
    # other two run on every construction here, while this one runs
    # only when no configuration is passed. The default path is the
    # file `Scrydex` would have written, which is why the directory is
    # pointed at the seeded one rather than the real cache.
    # Patched inside `config.utils`, because that is where
    # `resolve_db_path` reads both of them.
    monkeypatch.setattr(
        "scrydex.config.utils.default_cache_dir", lambda: db.parent,
    )
    monkeypatch.setattr("scrydex.config.utils.DEFAULT_DB_NAME", db.name)

    client = LocalScrydex()
    try:
        # `db_path` itself stays unset: the folder is resolved on open.
        assert client.config.storage.db_path is None
        assert client.config.storage.resolve_db_path() == db
        assert client.config.plan is None
    finally:
        asyncio.run(client.close())


# What it is not

async def test_there_is_no_session_to_reach_the_api_with(client):
    assert client._http is None
