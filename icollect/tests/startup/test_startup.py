from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database import DatabaseError
from api.content import (
    CatalogBuildError,
    ContentError,
)
from pools import PoolError
from icollect import __main__ as main

from .conftest import (
    ExplodingCatalogService,
    ExplodingSyncService,
    ExplodingPoolManager,
    FakeContentService,
    FakePoolManager,
    FakeDatabase,
)

if TYPE_CHECKING:
    from typing import Callable, Any
    from config import ICollectConfig
    from .conftest import FakeReport


# `startup()` resolves its five helpers as module attributes, so the
# seam is `icollect.__main__` itself. The helpers are left real here
# and only what they construct is replaced, so every label and every
# `record` call these assert on is the one production writes. The
# `pipeline` fixture installs the lot; a test that wants one step to
# fail replaces that step's collaborator over the top.
#
# The module is reached through the package because it has no bare
# spelling: a plain `import __main__` is pytest's own.


LABELS = [
    "Database connected",
    "Content synced",
    "Catalog cache loaded",
    "Draw pools initialized",
    "API services started",
]
"""Every label the pipeline records, in the order it records them."""


# ── The Doubles ───────────────────────────────────────────────────────────────

class ExplodingDatabase(FakeDatabase):
    """
    Fails `start()` with the error `_init_database` catches.

    Subclassed so the constructor keeps taking what the helper hands
    it, which is the part of the real `Database` this module cares
    about.
    """

    async def start(self) -> None:
        raise DatabaseError("unable to open database file")


class FakeICollectAPI:
    """
    Stands in for `iCollectAPI`, counting the two job calls.

    The real one builds a service layer over a live database, and
    `tests/api/test_core.py` owns what that does. What is left here is
    the final drain in `startup()`'s `finally`, which is what replaced
    `cog_unload` on the three flush cogs.
    """

    JOBS = 4

    def __init__(self, **wiring: Any) -> None:
        self.wiring  = wiring
        self.stopped = 0

    def start_jobs(self) -> int:
        return self.JOBS

    async def stop_jobs(self) -> None:
        self.stopped += 1


class FakeBotClient:
    """
    Stands in for `BotClient`, which opens a gateway connection.

    Discord is the one collaborator there is no real version of to
    build, and `start()` is where the boot would leave the process for
    good, so this is where these tests stop.
    """

    def __init__(self, **wiring: Any) -> None:
        self.wiring  = wiring
        self.started = 0

    async def __aenter__(self) -> FakeBotClient:
        return self

    async def __aexit__(self, *exception: object) -> None:
        return None

    async def start(self) -> None:
        self.started += 1


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def pipeline(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> FakeReport:
    """
    Wire the boot to doubles and hand back the report it records into.

    `StartupReport` is patched because `startup()` constructs the
    report itself, and reading a step back is the whole of what these
    tests do. `configure_logging` is patched because the real one
    reconfigures the process's handlers, which the suite owns.
    `_load_config` is patched so the pipeline runs against stated
    values rather than whatever the shipped index currently says.
    """
    config = make_config(
        sync     = {"on_startup": True},
        database = {"auto_migrate": False},
    )

    monkeypatch.setattr(main, "StartupReport", lambda: report)
    monkeypatch.setattr(main, "configure_logging", lambda settings: None)
    monkeypatch.setattr(main, "_load_config", lambda: config)
    monkeypatch.setattr(main, "Database", FakeDatabase)
    monkeypatch.setattr(main, "ContentService", FakeContentService)
    monkeypatch.setattr(main, "PoolManager", FakePoolManager)
    monkeypatch.setattr(main, "iCollectAPI", FakeICollectAPI)
    monkeypatch.setattr(main, "BotClient", FakeBotClient)

    return report


# ── The Pipeline Order ────────────────────────────────────────────────────────

async def test_every_step_records_its_label_in_pipeline_order(
    pipeline: FakeReport,
) -> None:
    await main.startup()

    assert pipeline.labels == LABELS


async def test_a_healthy_boot_records_every_step_as_ok(
    pipeline: FakeReport,
) -> None:
    await main.startup()

    assert [ok for _, ok, _ in pipeline.steps] == [True] * len(LABELS)


async def test_a_healthy_boot_leaves_the_block_for_the_bot_to_emit(
    pipeline: FakeReport,
) -> None:
    # `setup_hook` emits it, after the three bot-side steps this
    # pipeline cannot reach. A boot that emitted here would print the
    # block twice, and short three steps the first time.
    await main.startup()

    assert pipeline.emitted == 0


async def test_the_content_service_is_built_over_its_own_section(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
) -> None:
    # The service unpacks the four catalog settings now, so which
    # section it was handed is what the boot still decides. Handed the
    # wrong one, it would sync from the wrong directory and build with
    # the wrong settings, and no other suite would see it.
    built: list[FakeContentService] = []

    def record(session: object, *, config: Any) -> FakeContentService:
        service = FakeContentService(session, config=config)
        built.append(service)
        return service

    config = make_config(
        sync     = {"on_startup": True},
        database = {"auto_migrate": False},
    )
    monkeypatch.setattr(main, "_load_config", lambda: config)
    monkeypatch.setattr(main, "ContentService", record)

    await main.startup()

    assert built[0].config is config.api.content


# ── A Failed Phase ────────────────────────────────────────────────────────────

async def test_a_failed_database_stops_the_boot_before_the_sync(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main, "Database", ExplodingDatabase)

    with pytest.raises(DatabaseError):
        await main.startup()

    assert pipeline.labels == ["Database connected"]
    assert pipeline.steps[-1][1] is False


async def test_a_failed_cache_stops_the_boot_before_the_pools(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main, "ContentService", ExplodingCatalogService)

    with pytest.raises(CatalogBuildError):
        await main.startup()

    assert pipeline.labels == LABELS[:3]
    assert pipeline.steps[-1][1] is False


async def test_a_failed_pool_build_stops_the_boot_before_the_services(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main, "PoolManager", ExplodingPoolManager)

    with pytest.raises(PoolError):
        await main.startup()

    assert pipeline.labels == LABELS[:4]
    assert pipeline.steps[-1][1] is False


async def test_a_failure_emits_the_block_before_the_exception_leaves(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main, "ContentService", ExplodingCatalogService)

    with pytest.raises(CatalogBuildError):
        await main.startup()

    assert pipeline.emitted == 1


# ── The Content Exception ─────────────────────────────────────────────────────

async def test_a_failed_sync_records_false_and_the_boot_carries_on(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The one step that does not stop the boot. A catalog the bot can
    # serve from the last sync is worth more than no bot at all.
    monkeypatch.setattr(main, "ContentService", ExplodingSyncService)

    await main.startup()

    assert pipeline.labels == LABELS
    assert pipeline.steps[1][1] is False
    assert pipeline.emitted == 0


async def test_a_sync_left_off_records_ok_with_skipped(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
) -> None:
    config = make_config(
        sync     = {"on_startup": False},
        database = {"auto_migrate": False},
    )
    monkeypatch.setattr(main, "_load_config", lambda: config)

    await main.startup()

    assert pipeline.steps[1] == ("Content synced", True, "skipped")


# ── The Final Drain ───────────────────────────────────────────────────────────

async def test_the_jobs_are_stopped_once_the_bot_is_done(
    pipeline:    FakeReport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A restart that skipped the drain drops whatever an interval had
    # buffered, which is why it sits in a `finally`.
    built: list[FakeICollectAPI] = []

    def record(**wiring: Any) -> FakeICollectAPI:
        api = FakeICollectAPI(**wiring)
        built.append(api)
        return api

    monkeypatch.setattr(main, "iCollectAPI", record)

    await main.startup()

    assert built[0].stopped == 1
