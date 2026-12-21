from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
from random import Random
import subprocess
import contextlib
import sys

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy import event

from database.repositories import SeriesRepository
from lib.enums import (
    PaymentType,
    Currency,
)
from api.economy import transaction_buffer
from api.accounts import status_cache
from database.models import Base
from database import Database
from config import ICollectConfig
from pools import PoolError
from api.content.live import publish_catalog, live_catalog
from api.dailies import DailyService
from api.core import iCollectAPI
from bot import BotClient

from ..fakes import NO_SECTIONS
from ..database.factories import build_series
from ..database.helpers import as_fields

if TYPE_CHECKING:
    from typing import AsyncGenerator
    from database.types import (
        AsyncSession,
        AsyncEngine,
    )
    from api.content import SyncReport


@pytest_asyncio.fixture
async def engine() -> AsyncGenerator[AsyncEngine, None]:
    """
    An engine this module owns, with the schema rebuilt per test.

    Shadows the session-scoped `engine` in `tests/conftest.py`, which
    these tests cannot use. What they read is the real transaction
    boundary, so they bind their own sessionmaker to the engine rather
    than joining the `session` fixture's transaction, and a commit of
    theirs is a real commit. The root fixture's rollback never sees it,
    so the rows would outlive the test and the next one would collide
    on `series.name` as the factory sequences restart.

    Foreign keys are on for the same reason the root fixture turns them
    on: the content rows these tests commit carry RESTRICT clauses, and
    a test added here that leaned on one would otherwise pass without
    the constraint existing.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _configure_connection(dbapi_connection, connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


# `Database.start()` cannot be used here: it calls `create_async_engine`
# with `pool_size`, which SQLite's in-memory StaticPool rejects, and it
# would build a schemaless database besides. Binding the real `Database`
# to the `engine` fixture gives the real `get_session` over the real
# tables, which is what the transaction boundary has to be read through.
@pytest.fixture
def database(engine: AsyncEngine) -> Database:
    """
    A real `Database` bound to the test engine.
    """
    database = object.__new__(Database)
    database.engine       = engine
    database.sessionmaker = async_sessionmaker(
        bind             = engine,
        expire_on_commit = False,
    )
    return database


@pytest.fixture
def api(database: Database) -> iCollectAPI:
    """
    An `iCollectAPI` over the test database, with no projections built.

    Nothing has published a catalog and `pools` is None, because
    nothing the transaction boundary does reads either one. The config
    it holds is the empty section, for the same reason.
    """
    return iCollectAPI(
        config   = NO_SECTIONS,
        database = database,
        pools    = None,
    )


@pytest_asyncio.fixture
async def reader(engine: AsyncEngine) -> AsyncGenerator[SeriesRepository, None]:
    """
    A repository on its own session, for reading back what committed.
    """
    sessionmaker = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with sessionmaker() as session:
        yield SeriesRepository(session)


# ── The Transaction Boundary ──────────────────────────────────────────────────

async def test_get_service_constructs_the_class_over_a_live_session(
    api: iCollectAPI,
) -> None:
    async with api.get_service(SeriesRepository) as repo:
        assert isinstance(repo, SeriesRepository)
        assert await repo.count() == 0


async def test_get_service_commits_what_the_block_wrote(
    api: iCollectAPI,
    reader:  SeriesRepository,
) -> None:
    series = build_series()

    async with api.get_service(SeriesRepository) as repo:
        await repo.create(**as_fields(series))

    assert await reader.get(series.id) is not None


async def test_get_service_rolls_back_when_the_block_raises(
    api: iCollectAPI,
    reader:  SeriesRepository,
) -> None:
    series = build_series()

    with pytest.raises(RuntimeError):
        async with api.get_service(SeriesRepository) as repo:
            await repo.create(**as_fields(series))
            raise RuntimeError("the command failed after writing")

    assert await reader.get(series.id) is None


async def test_get_service_re_raises_rather_than_swallowing(
    api: iCollectAPI,
) -> None:
    with pytest.raises(ValueError, match="the original"):
        async with api.get_service(SeriesRepository):
            raise ValueError("the original")


async def test_get_service_forwards_its_keywords_to_the_constructor(
    api: iCollectAPI,
) -> None:
    # The convention every service is written against: `session` first,
    # positionally, and everything else by keyword.
    recorded = {}

    class Recorder:
        def __init__(self, session, **kwargs) -> None:
            recorded["session"] = session
            recorded.update(kwargs)

    async with api.get_service(Recorder, catalog="a", pool_id="b"):
        pass

    assert recorded["catalog"] == "a"
    assert recorded["pool_id"] == "b"
    assert recorded["session"] is not None


# ── Client Independence ───────────────────────────────────────────────────────

def test_importing_the_api_pulls_in_no_discord_at_all() -> None:
    """
    The one probe that still pays a cold interpreter, deliberately.

    Every other import check in the suite now reads the `import_deltas`
    map, which one subprocess fills by importing each module in turn
    and popping what it added. Popping is not starting over: it makes
    Python re-execute a module, but it cannot undo what an earlier
    import did to a module that stayed resident, or to C extension
    state. A rule that only breaks under that is a rule the map would
    report as held.

    So one check keeps its own interpreter, and this is the one worth
    it. `api.core` is the service layer's root, every other `api`
    package sits under it, and a second client importing it without
    discord.py installed is the guarantee the whole layer exists for.
    If the map and this ever disagree, the map is the one that is
    wrong.
    """
    # The transaction and the four handles belong to something a second
    # client can import without installing the first client's
    # dependencies.
    probe = (
        "import icollect, api.core, sys;"
        "print(any(k == 'discord' or k.startswith('discord.')"
        " for k in sys.modules))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output = True,
        text           = True,
        check          = True,
    )

    assert result.stdout.strip() == "False"


# ── The Client's Forwarding ───────────────────────────────────────────────────

# `BotClient.__init__` builds a gateway client and reads the icon
# manifest off disk, neither of which the forwarding needs. The instance
# is allocated without it so the real properties are read off the real
# class rather than a stand-in that reimplements them.
@pytest.fixture
def client(api: iCollectAPI) -> BotClient:
    """
    A `BotClient` holding an API and nothing else.
    """
    client = object.__new__(BotClient)
    client.api = api
    return client


def test_the_client_reads_every_handle_off_the_api(
    client:  BotClient,
    api: iCollectAPI,
) -> None:
    assert client.db         is api.database
    assert client.app_config is api.config
    assert client.pools      is api.pools


def test_assigning_the_clients_pools_replaces_the_apis(
    client:  BotClient,
    api: iCollectAPI,
) -> None:
    client.pools = "rebuilt"

    assert api.pools == "rebuilt"
    assert client.pools  == "rebuilt"


async def test_the_clients_get_service_opens_the_apis_transaction(
    client: BotClient,
    reader: SeriesRepository,
) -> None:
    series = build_series()

    async with client.get_service(SeriesRepository) as repo:
        await repo.create(**as_fields(series))

    assert await reader.get(series.id) is not None


# ── Rebuilds ──────────────────────────────────────────────────────────────────

# The three rebuilds each need the real config sections they read, so
# this reads the shipped `config/` rather than inventing a literal:
# their whole job is to re-run what startup ran.
@pytest.fixture
def configured(database: Database, monkeypatch: pytest.MonkeyPatch) -> iCollectAPI:
    """
    An `iCollectAPI` over the test database and the shipped config.
    """
    monkeypatch.setenv("ICOLLECT_DISCORD_TOKEN", "a-token")
    monkeypatch.setenv("ICOLLECT_DATABASE_URL", "sqlite+aiosqlite:///:memory:")

    root   = Path(__file__).resolve().parents[2]
    config = ICollectConfig.from_yaml(root / "config" / "icollect.yml")

    return iCollectAPI(
        config   = config,
        database = database,
        pools    = None,
    )


# The sync runs inside `api.content()`, which is what the admin panel's
# operation does. `ContentSync` commits the session itself and
# `get_service` commits it again on exit, so this is also where the
# second commit is exercised: it finds nothing to write and is a no-op.
async def _sync(api: iCollectAPI) -> SyncReport:
    """Re-run the YAML content sync through `api.content()`."""
    async with api.content() as content:
        return await content.sync()


# The three tests that sync content each sync the whole
# shipped catalog and cost about 26 seconds. `flow` is hand-applied
# because the tier hook reads the fixtures a test resolves, and these
# three resolve the same `configured` as the seven fast ones around
# them: what makes them a flow is the call, which no fixture reports.
@pytest.mark.flow
async def test_rebuilding_the_catalog_replaces_both_handles(
    configured: iCollectAPI,
) -> None:
    # In the real sequence content is synced first, which is why the
    # admin panel makes them two buttons. Done here in one test because
    # the pools are built from the catalog and the catalog from the rows.
    await _sync(configured)

    store = await configured.rebuild_catalog()

    assert live_catalog() is store
    assert configured.pools is not None
    assert configured.pools.pool_count > 0


@pytest.mark.flow
async def test_rebuilding_the_pools_replaces_only_the_pools(
    configured: iCollectAPI,
) -> None:
    await _sync(configured)
    await configured.rebuild_catalog()
    store  = live_catalog()
    before = configured.pools

    after = configured.rebuild_pools()

    assert after is not before
    assert configured.pools is after
    assert live_catalog() is store


async def test_a_failed_pool_build_leaves_the_previous_pair_serving(
    configured: iCollectAPI,
) -> None:
    # The guarantee the admin rebuild rests on: against an empty catalog
    # every pool resolves to nothing and `strict_validation` raises, and
    # at that point neither handle may have been swapped. A new catalog
    # with no pools against it is the state `DrawRoller` cannot survive.
    publish_catalog("the previous catalog")
    configured.pools = "the previous pools"

    with pytest.raises(PoolError):
        await configured.rebuild_catalog()

    assert live_catalog() == "the previous catalog"
    assert configured.pools == "the previous pools"


@pytest.mark.flow
async def test_syncing_content_writes_rows_and_leaves_the_catalog_alone(
    configured: iCollectAPI,
) -> None:
    # One action, one effect. The sync writes rows; the catalog in
    # memory is still the one built from the previous rows, which is why
    # the admin panel makes rebuilding a second button.
    report = await _sync(configured)

    assert report.committed
    assert live_catalog() is None


# ── The Achievement Index ─────────────────────────────────────────────────────

def test_the_achievement_index_carries_the_shipped_definitions(
    configured: iCollectAPI,
) -> None:
    section = configured.config.api.achievements

    assert len(configured.achievement_index.definitions) == (
        len(section.definitions)
    )


def test_the_achievement_index_is_built_once(
    configured: iCollectAPI,
) -> None:
    # Process-scoped, like the payment throttle: the arranging is paid
    # at first use rather than per draw.
    assert configured.achievement_index is configured.achievement_index


def test_an_unconfigured_achievements_section_indexes_nothing(
    api: iCollectAPI,
) -> None:
    # Absent leaves every event answering with no candidates, so a
    # caller does not branch on whether the section is there.
    assert api.achievement_index.definitions == ()


# ── The Dailies Provider ──────────────────────────────────────────────────────

async def test_the_dailies_provider_binds_the_shipped_sections(
    configured:  iCollectAPI,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The one thing a provider can get wrong is which section it reads,
    # and the service takes four values off two of them. Recording the
    # keywords names the mis-binding the service's own tests cannot:
    # they are handed the right figures by their conftest.
    recorded = {}

    @contextlib.asynccontextmanager
    async def record(cls, **kwargs):
        recorded["cls"] = cls
        recorded.update(kwargs)
        yield None

    monkeypatch.setattr(configured, "get_service", record)
    rng = Random(5)

    async with configured.dailies(rng=rng):
        pass

    api = configured.config.api

    assert recorded["cls"]     is DailyService
    assert recorded["config"]  is api.dailies
    assert recorded["unlocks"] is api.leveling.unlocks
    assert recorded["catalog"] is live_catalog()
    assert recorded["pools"]   is configured.pools
    assert recorded["rng"]     is rng


async def test_the_dailies_provider_opens_the_real_service(
    configured: iCollectAPI,
) -> None:
    async with configured.dailies() as service:
        assert isinstance(service, DailyService)


# ── Status Cache ──────────────────────────────────────────────────────────────

def test_the_status_cache_is_live_with_no_cog_loaded(
    configured: iCollectAPI,
) -> None:
    # Phase 10's whole point, and the one deliberate behaviour change in
    # the roadmap. The accounts cog's `setup` used to configure it, so a
    # skipped or excluded cog left the seven features gating on
    # `is_registered` querying the database on every command, silently.
    # Nothing here adds a cog.
    section = configured.config.api.accounts.cache
    cache   = status_cache()

    assert cache.enabled is section.enabled
    assert cache._ttl    == section.ttl_seconds


def test_an_unconfigured_accounts_section_leaves_the_cache_disabled() -> None:
    # Absent is not `enabled: false`: there is no accounts feature to
    # cache the status of, so the disabled cache the package imports
    # with is the right answer rather than a configuration error.
    iCollectAPI(
        config   = NO_SECTIONS,
        database = None,
        pools    = None,
    )

    assert status_cache().enabled is False


# ── The Transaction Buffer ────────────────────────────────────────────────────

def test_the_transaction_buffer_is_bounded_with_no_cog_loaded(
    configured: iCollectAPI,
) -> None:
    # The economy extension's `setup` used to apply this bound, so an
    # excluded or failed cog left the buffer unbounded while every
    # service kept appending to it. The extension is gone now, and the
    # bound is applied here.
    assert transaction_buffer().max_entries == (
        configured.config.api.economy.max_entries
    )


# ── Maintenance ───────────────────────────────────────────────────────────────

async def test_stopping_the_jobs_drains_the_transaction_buffer(
    configured: iCollectAPI,
    session:    AsyncSession,
) -> None:
    # What `cog_unload` used to guarantee. A restart that skipped the
    # final drain would leave balances that moved with no log row
    # saying so.
    async with configured.economy() as transactions:
        await transactions.system_to_player(
            500_001,
            type     = PaymentType.DRAW_REWARD,
            currency = Currency.COIN,
            amount   = 10,
            balance  = 10,
        )

    assert transaction_buffer().pending == 1

    configured.start_jobs()
    await configured.stop_jobs()

    assert transaction_buffer().pending == 0


async def test_an_unconfigured_economy_section_registers_no_flush(
    api: iCollectAPI,
) -> None:
    # A job whose section is absent is not registered at all: there is
    # nothing to flush if nothing is configured to buffer.
    api.start_jobs()
    await api.stop_jobs()

    assert api._jobs._jobs == []
