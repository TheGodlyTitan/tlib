from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import subprocess
import json
import sys

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool
from sqlalchemy import event

# The bare spellings below are only importable once this has run:
# `icollect/__init__.py` is what puts the package directory on the
# path. This conftest is collected before any test module, so the one
# import here covers the whole suite.
import icollect  # noqa: F401

from database.models import Base
from api.economy import (
    TransactionService,
    transaction_buffer,
)
from api import accounts
from api.achievements import index as achievement_index
from api.payments import throttle as payment_throttle
from api.content import live as content_live

from tests.database.factories import reset_sequences

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Generator,
        Awaitable,
        Callable,
    )
    from database.types import (
        AsyncSession,
        AsyncEngine,
    )


# The engine, the session and factory determinism are shared by every
# suite that touches the schema: the repository tests and the catalog
# tests both build against the real tables rather than a fake. They live
# here rather than in one suite's conftest so the other can reach them
# without a `pytest_plugins` hop, which pytest only permits at the root.
#
# The transaction buffer is here for a different reason: it is one
# object for the whole process, and any service that moves currency
# appends to it. A suite that does not know it touched the economy can
# still leave entries behind, so the reset is autouse and global rather
# than something each suite has to remember.
#
# The account status cache is here on the same grounds. Seven suites
# used to carry a copy of the same reset, one of them noting it was
# copied from two others, because any service that resolves a player's
# status reaches `api.accounts`' process-wide cache. One autouse
# fixture at the root is the version a new suite cannot forget.
#
# The achievement index and the payment throttle joined them when
# `iCollectAPI` stopped building either lazily per instance. Both are
# now module singletons their package owns, and any test that
# constructs a configured API replaces them for every test after it.


# ── Tiering ───────────────────────────────────────────────────────────────────

def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """
    Mark every collected test with the tier its fixtures put it in.

    `integration` is what resolves `session` or `engine` and `unit` is
    everything else, so the tier is a fact about what a test uses
    rather than a claim about where it sits. `slow` sits on top of
    whichever of the two the migration suite landed in.

    `flow` is the exception, and the only marker written by hand: a
    flow test boots the real pipeline over a scratch database of its
    own, so it resolves neither fixture and nothing it requests
    reports what it costs. Left out of `unit` rather than added to it,
    because `-m unit` is what runs on every push and a full catalog
    sync has no business there.

    Raises
    ------
    `pytest.UsageError`
        If a test carries a hand-written `unit` while resolving
        `session` or `engine`, which is a pairing the hook itself
        cannot produce.
    """
    mistiered: list[str] = []

    for item in items:
        fixtures = item.fixturenames
        database = "session" in fixtures or "engine" in fixtures

        if database:
            if any(item.iter_markers(name="unit")):
                mistiered.append(item.nodeid)
            item.add_marker(pytest.mark.integration)
        elif not any(item.iter_markers(name="flow")):
            item.add_marker(pytest.mark.unit)

        # Matched on the tail rather than the full path, so the module
        # keeps its marker if the tree above it moves.
        if "database/test_migrations.py" in item.nodeid:
            item.add_marker(pytest.mark.slow)

    if mistiered:
        offenders = "\n  ".join(mistiered)
        raise pytest.UsageError(
            "`unit` is hand-written on a test that resolves `session` "
            "or `engine`, which the tier hook marks `integration`:"
            f"\n  {offenders}",
        )


# ── Import Probes ─────────────────────────────────────────────────────────────

# Five modules guard an import rule by asking what a module adds to
# `sys.modules`, and `sys.modules` is process-wide: pytest has loaded
# the bot long before any of them runs. Each of their checks used to
# spawn an interpreter of its own to get a clean one, 45 interpreters
# across the five files for 147s of the suite. One answers all 45.
#
# The targets are globbed rather than listed, so a promoted service or
# a new cog joins the map without being named here. A module asking the
# map for a key it does not hold gets a `KeyError`, which is what says
# the map and that module's own list have drifted apart.

_REPO = Path(__file__).resolve().parents[1]

# Below the service layer first, then the service layer, because the
# probe measures a stratum before anything standing on it: a rule
# broken low down is then reported against the module that broke it
# rather than against its first importer.
_FLOOR = [
    "lib",
    "errors",
    "utils.pydantic",
    "utils.logging",
    "database",
    "pools",
]

_PROBE_TARGETS = [
    *_FLOOR,
    *sorted(
        f"api.{path.parent.name}"
        for path in (_REPO / "icollect" / "api").glob("*/__init__.py")
    ),
    "api.core",
    "api.types",
]

_PROBE_COGS = sorted(
    f"bot.cogs.{path.parent.name}"
    for path in (_REPO / "icollect" / "bot" / "cogs").glob("*/__init__.py")
)

# Two things in the probe below are deliberate and neither is a clean
# pop of the whole delta.
#
# It restores only what the repo owns, plus `discord`. Popping
# sqlalchemy and pydantic as well makes every target re-execute them,
# which measured 40s against 6s, and neither is under test here: the
# question each target answers is what `icollect` modules it reached
# and whether `discord` was one of them.
#
# And the cogs are measured after `import bot` rather than from the
# floor baseline, which is what the per-test probes did too. Python
# runs every parent package on the way to a leaf, so a cog cannot
# avoid loading `bot`; the rule is about what its root adds on top.
# `discord` stays resident across that half for the same reason.
_PROBE = """
import icollect, importlib, json, sys
from pathlib import Path

ROOT = str(Path(icollect.__file__).parent)


def owned(name):
    file = getattr(sys.modules[name], "__file__", None)
    return file is not None and file.startswith(ROOT)


def deltas(targets, drop_discord):
    base   = set(sys.modules)
    probed = {}
    for name in targets:
        importlib.import_module(name)
        delta = probed[name] = sorted(set(sys.modules) - base)
        for key in delta:
            discord = key.split(".")[0] == "discord"
            if owned(key) or (drop_discord and discord):
                del sys.modules[key]
    return probed


probed = deltas(json.loads(sys.argv[1]), True)
importlib.import_module("bot")
probed.update(deltas(json.loads(sys.argv[2]), False))

print(json.dumps(probed))
"""


@pytest.fixture(scope="session")
def import_deltas() -> dict[str, list[str]]:
    """
    What each guarded module adds to `sys.modules`, in one interpreter.

    Keyed by module name, valued by the `sys.modules` keys importing it
    added. A `bot.cogs.*` entry is measured against `import bot` having
    already run, and every other entry against the bare interpreter,
    which is the baseline each rule is written about.

    One interpreter is not one interpreter per module, and that is the
    guarantee this trades for the time. `tests/api/test_core.py` keeps
    a real subprocess as the cross-check.
    """
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            _PROBE,
            json.dumps(_PROBE_TARGETS),
            json.dumps(_PROBE_COGS),
        ],
        capture_output = True,
        text           = True,
    )
    if result.returncode:
        pytest.fail(f"the import probe failed:\n{result.stderr}")

    return json.loads(result.stdout)


# ── Determinism ───────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_factory_sequences() -> None:
    """
    Restart factory ID sequences before every test.

    Sequences are what let a test ask for "another card" without naming
    it; resetting them per-test keeps those generated names identical
    from run to run, so a failure message points at `card_2` today and
    `card_2` tomorrow.
    """
    reset_sequences()


# ── Database ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="session")
async def engine() -> AsyncGenerator[AsyncEngine, None]:
    """
    One in-memory SQLite engine, with the schema built once.

    `StaticPool` is what makes a shared engine possible: a `:memory:`
    database belongs to the connection that opened it, so the default
    pool would hand the second checkout a second, empty database. The
    static pool holds one connection open for the session, and the 24
    tables created below live for as long as it does.

    The per-test isolation this gives up is handed to `session`, which
    rolls every test back to a savepoint instead.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass = StaticPool,
    )

    # SQLite ignores foreign keys unless asked not to. Without this the
    # RESTRICT clauses the content models depend on are inert, and every
    # protected-delete test would silently pass.
    #
    # Clearing `isolation_level` is what makes `session`'s savepoint
    # real. The sqlite3 driver suppresses the `BEGIN` of its own accord
    # and emits one only before DML, so a `SAVEPOINT` issued first runs
    # in autocommit and the matching `RELEASE` writes rather than
    # nesting. Disabling that and emitting the `BEGIN` below is
    # SQLAlchemy's documented remedy, and without it the rollback at
    # the end of a committing test keeps nothing back.
    @event.listens_for(engine.sync_engine, "connect")
    def _configure_connection(dbapi_connection, connection_record) -> None:
        dbapi_connection.isolation_level = None

        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    @event.listens_for(engine.sync_engine, "begin")
    def _begin(connection) -> None:
        connection.exec_driver_sql("BEGIN")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session(engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """
    A fresh AsyncSession per test, inside a transaction that rolls back.

    The engine is shared, so the schema is not rebuilt between tests and
    something else has to put the rows back. An outer transaction on the
    connection does it: the session joins that transaction rather than
    owning one, and the rollback on teardown discards everything the
    test wrote.

    `join_transaction_mode="create_savepoint"` is what keeps `commit`
    and `flush_transactions` meaning what they meant. A commit inside
    the test releases a savepoint rather than ending the outer
    transaction, so a test still commits where the interaction it stands
    for commits, and the rollback still reaches it.

    `expire_on_commit=False` keeps model instances usable after a flush,
    so a test can hold on to a row it created and compare against it.
    """
    async with engine.connect() as connection:
        outer        = await connection.begin()
        sessionmaker = async_sessionmaker(
            connection,
            expire_on_commit      = False,
            join_transaction_mode = "create_savepoint",
        )
        async with sessionmaker() as session:
            yield session
        await outer.rollback()


# ── The Economy ───────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_transaction_buffer() -> Generator[None, None, None]:
    """
    Empty the shared transaction buffer around every test.

    `TransactionService` appends to one process-wide buffer, so a draw
    in one test would otherwise be flushed by another, and a test
    asserting on `pending` would count entries it never caused.

    The bound is restored too. `iCollectAPI.__init__` configures it in
    place rather than replacing the buffer, so a test building an API
    over the shipped config would otherwise leave its ceiling behind.
    """
    buffer = transaction_buffer()
    bound  = buffer.max_entries

    buffer.clear()
    yield
    buffer.configure(max_entries=bound)
    buffer.clear()


# ── Accounts ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_status_cache() -> Generator[None, None, None]:
    """
    Restore the shared account status cache around every test.

    `bot.cogs.accounts.setup` replaces it and the account
    checks fall back to it when given no cache of their own, so a test
    that enabled one with a long TTL would otherwise leave a later test
    reading a status that no longer holds. A test that banned a player
    would leave them banned for the next one.
    """
    original = accounts._STATUS_CACHE
    yield
    accounts._STATUS_CACHE = original
    original.clear()


# ── Achievements ──────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_achievement_index() -> Generator[None, None, None]:
    """
    Restore the shared achievement index around every test.

    `iCollectAPI.__init__` replaces it from the loaded definitions, so
    a test building an API over the shipped config would otherwise
    leave the next one evaluating against fifty-six definitions it
    never configured.
    """
    original = achievement_index._INDEX
    yield
    achievement_index._INDEX = original


# ── Payments ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_payment_throttle() -> Generator[None, None, None]:
    """
    Restore the shared payment throttle around every test.

    `iCollectAPI.__init__` replaces it from the payments section, so a
    test configuring real cooldowns would otherwise leave a later
    transfer refused for a window it never opened.
    """
    original = payment_throttle._THROTTLE
    yield
    payment_throttle._THROTTLE = original


# ── Content ───────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_live_catalog() -> Generator[None, None, None]:
    """
    Restore the published catalog around every test.

    `publish_catalog` rebinds one module-level name, so a suite that
    published its own catalog would otherwise leave the next one
    reading it. `tests/api/test_core.py` publishes the string
    `"rebuilt"`, which reaches a profile or a catalog page as a catalog
    that is not a `Catalog`.
    """
    original = content_live._CATALOG
    yield
    content_live._CATALOG = original


@pytest.fixture
def commit(session: AsyncSession) -> Callable[[], Awaitable[None]]:
    """
    Commit, which is what releases staged transaction entries.

    `TransactionService` stages a buffered entry until the session
    commits, so the flush can never write a movement whose balance
    change rolled back. A test asserting on what is buffered has to
    commit first, exactly as the interaction it stands for does.
    """
    async def write() -> None:
        await session.commit()
    return write


@pytest.fixture
def flush_transactions(
    session: AsyncSession,
) -> Callable[[], Awaitable[int]]:
    """
    Commit, then write the buffered entries and report how many landed.

    What a test asserting on `payment_history` calls after the action
    that moved the currency. The commit is part of it because nothing
    reaches the buffer without one, and in production the flush is a
    different session entirely. Goes through the real service, so it
    exercises the path `TransactionFlushJob` drives rather than a
    shortcut around it.
    """
    async def flush() -> int:
        await session.commit()
        return await TransactionService(session).flush()
    return flush
