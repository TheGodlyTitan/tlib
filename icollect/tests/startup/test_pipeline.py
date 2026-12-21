from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

import pytest

from lib.enums import ContentScope
from database.models import Base
from database import DatabaseError
from api.content import (
    CatalogBuildError,
    EntityError,
    SyncReport,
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


# Each helper takes the collaborators it needs as parameters, so these
# drive the five directly and leave the order they run in to
# `test_startup.py`. What a helper constructs for itself, the database,
# the content service and the pool manager, is a module attribute of
# `icollect.__main__` and is patched there. The content service is one
# of those: it binds the session the helper opened, so the helper is
# the only thing that can build it.
#
# That module is the one with no bare spelling, since a plain `import
# __main__` is pytest's own, so it is reached through the package. The
# dotted long path `test_short_imports.py` forbids would be a second
# copy of a stratum; this is the only way to name this one.


def _database() -> FakeDatabase:
    """A started database, for the two helpers that open a session."""
    return FakeDatabase(url="sqlite+aiosqlite:///:memory:")


def _content(
    monkeypatch: pytest.MonkeyPatch,
    cls:         type[FakeContentService] = FakeContentService,
    *,
    result:      SyncReport | None = None,
) -> list[FakeContentService]:
    """
    Patch the service the two content helpers construct.

    Returns
    -------
    `list[FakeContentService]`
        Every service a helper built, in order, which is how a test
        reads the session and the section it was handed.
    """
    built: list[FakeContentService] = []

    def record(session: object, *, config: Any) -> FakeContentService:
        service = cls(session, config=config, result=result)
        built.append(service)
        return service

    monkeypatch.setattr(main, "ContentService", record)
    return built


# ── Loading The Config ────────────────────────────────────────────────────────

def test_a_config_that_will_not_load_exits_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main, "CONFIG", Path("config/not-an-index.yml"))

    with pytest.raises(SystemExit) as exit_:
        main._load_config()

    assert exit_.value.code == 1


# ── Initializing The Database ─────────────────────────────────────────────────

async def test_the_database_is_started_created_then_verified(
    monkeypatch:  pytest.MonkeyPatch,
    make_config:  Callable[..., ICollectConfig],
    report:       FakeReport,
) -> None:
    # `create_all` only ever creates, so the verify is what catches a
    # model column no migration has reached. A boot that created
    # without verifying would pass every other assertion here.
    monkeypatch.setattr(main, "Database", FakeDatabase)
    config = make_config(database={"auto_migrate": False})

    database = await main._init_database(config, report)

    assert database.calls == ["start", "create_all", "verify_schema"]


async def test_a_connected_database_records_its_table_count(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    monkeypatch.setattr(main, "Database", FakeDatabase)
    config = make_config(database={"auto_migrate": False})

    await main._init_database(config, report)

    tables = len(Base.metadata.tables)
    assert report.steps == [
        ("Database connected", True, f"{tables} tables"),
    ]


@pytest.mark.parametrize("auto_migrate", [True, False])
async def test_migrations_run_only_when_auto_migrate_is_on(
    auto_migrate: bool,
    monkeypatch:  pytest.MonkeyPatch,
    make_config:  Callable[..., ICollectConfig],
    report:       FakeReport,
) -> None:
    runs: list[Path] = []

    async def record(root: Path) -> None:
        runs.append(root)

    monkeypatch.setattr(main, "run_migrations", record)
    monkeypatch.setattr(main, "Database", FakeDatabase)
    config = make_config(database={"auto_migrate": auto_migrate})

    await main._init_database(config, report)

    assert runs == ([main.ROOT] if auto_migrate else [])


async def test_the_database_is_built_from_the_configured_values(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    monkeypatch.setattr(main, "Database", FakeDatabase)
    config = make_config(
        database = {
            "url":          "sqlite+aiosqlite:///:memory:",
            "echo":         True,
            "pool_size":    9,
            "auto_migrate": False,
        },
    )

    database = await main._init_database(config, report)

    settings = config.database
    assert (database.url, database.echo, database.pool_size) == (
        settings.url, settings.echo, settings.pool_size,
    )


async def test_a_malformed_url_records_false_and_reraises(
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    # The real `Database`, deliberately: what the helper catches has to
    # be what `start()` actually raises, and `InvalidDatabaseURL` is a
    # `DatabaseError` subclass. The URL never parses, so no engine is
    # built and nothing connects.
    config = make_config(
        database = {
            "url":          "definitely not a url",
            "auto_migrate": False,
        },
    )

    with pytest.raises(DatabaseError):
        await main._init_database(config, report)

    label, ok, detail = report.steps[0]
    assert (label, ok) == ("Database connected", False)
    assert "definitely not a url" in detail


# ── Syncing The Content ───────────────────────────────────────────────────────

async def test_a_sync_left_off_records_skipped_and_opens_no_session(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    database = _database()
    config   = make_config(sync={"on_startup": False})
    built    = _content(monkeypatch)

    await main._sync_content(database, config, report)

    assert report.steps == [("Content synced", True, "skipped")]
    assert database.sessions == 0
    assert built == []


async def test_a_completed_sync_records_its_row_count(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    result = SyncReport()
    result.created(ContentScope.CARD, 1_200)
    config = make_config(sync={"on_startup": True})
    built  = _content(monkeypatch, result=result)

    await main._sync_content(_database(), config, report)

    assert report.steps == [("Content synced", True, "1,200 rows")]
    assert built[0].config is config.api.content


async def test_a_sync_with_failures_still_records_ok_with_the_count(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    # The mark keeps meaning that a step did not finish, so a sync that
    # ran and collected failures is `[OK]` with the count in the
    # detail. Only a sync that raised is `[!!]`.
    result = SyncReport()
    result.created(ContentScope.CARD, 10)
    result.failed(EntityError(ContentScope.CARD, "test1-1", "bad rarity"))
    config = make_config(sync={"on_startup": True})
    _content(monkeypatch, result=result)

    await main._sync_content(_database(), config, report)

    assert report.steps == [("Content synced", True, "10 rows, 1 failed")]


async def test_a_failed_sync_records_false_and_does_not_raise(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    config = make_config(sync={"on_startup": True})
    _content(monkeypatch, ExplodingSyncService)

    await main._sync_content(_database(), config, report)

    label, ok, detail = report.steps[0]
    assert (label, ok) == ("Content synced", False)
    assert "not a directory" in detail


# ── Building The Cache ────────────────────────────────────────────────────────

async def test_a_built_cache_records_its_card_and_print_counts(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    _content(monkeypatch)

    store = await main._build_catalog(_database(), make_config(), report)

    assert len(store.cards) == FakeContentService.CARDS
    assert report.steps == [
        ("Catalog cache loaded", True, "1,200 cards / 3,400 prints"),
    ]


async def test_a_built_catalog_is_published_not_only_returned(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    # The boot's one publish. A helper that returned the catalog
    # without publishing it would leave every reader on a shared
    # catalog of None, and the four catalog settings it was built with
    # are `tests/api/content/test_service.py`'s subject now.
    built = _content(monkeypatch)

    store = await main._build_catalog(_database(), make_config(), report)

    assert built[0].published == [store]
    assert built[0].catalog is store


async def test_a_cache_error_records_false_and_reraises(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    _content(monkeypatch, ExplodingCatalogService)

    with pytest.raises(CatalogBuildError):
        await main._build_catalog(_database(), make_config(), report)

    label, ok, detail = report.steps[0]
    assert (label, ok) == ("Catalog cache loaded", False)
    assert "no such table: cards" in detail


# ── Building The Pools ────────────────────────────────────────────────────────

def test_built_pools_record_their_count(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    monkeypatch.setattr(main, "PoolManager", FakePoolManager)
    config = make_config()

    main._build_pools(object(), config, report)

    count = FakePoolManager.pool_count
    assert report.steps == [
        ("Draw pools initialized", True, f"{count} pools"),
    ]


def test_the_pools_are_built_from_the_catalog_and_the_pool_config(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    monkeypatch.setattr(main, "PoolManager", FakePoolManager)
    config = make_config()
    catalog = object()

    pools = main._build_pools(catalog, config, report)

    assert (pools.catalog, pools.config) == (catalog, config.pools)


def test_a_pool_error_records_false_and_reraises(
    monkeypatch: pytest.MonkeyPatch,
    make_config: Callable[..., ICollectConfig],
    report:      FakeReport,
) -> None:
    monkeypatch.setattr(main, "PoolManager", ExplodingPoolManager)
    config = make_config()

    with pytest.raises(PoolError):
        main._build_pools(object(), config, report)

    label, ok, detail = report.steps[0]
    assert (label, ok) == ("Draw pools initialized", False)
    assert "sum to 98.0" in detail
