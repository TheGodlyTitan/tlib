from __future__ import annotations
from dotenv import load_dotenv
from pathlib import Path
import asyncio
import logging
import sys

from utils.logging import (
    configure_logging,
    StartupReport,
)
from errors import ConfigError

from config import ICollectConfig
from database import (
    Database,
    DatabaseError,
    run_migrations,
)
from database.models import Base
from api.content import (
    CatalogBuildError,
    ContentService,
    ContentError,
    Catalog,
)
from pools import (
    PoolManager,
    PoolError
)
from api.core import iCollectAPI
from bot import BotClient


load_dotenv()


ROOT   = Path(__file__).parent.parent
LOG    = logging.getLogger("icollect")
CONFIG = Path("config/icollect.yml")


def _load_config() -> ICollectConfig:
    """
    Load and return the application config, exiting on failure.
    """
    try:
        return ICollectConfig.from_yaml(CONFIG)
    except ConfigError:
        LOG.exception("Startup failed while loading config")
        sys.exit(1)


async def _init_database(
    config: ICollectConfig,
    report: StartupReport,
) -> Database:
    """
    Run migrations if configured, then start, build and verify the
    database before returning it.
    """
    try:
        if config.database.auto_migrate:
            await run_migrations(ROOT)
        else:
            LOG.debug("auto_migrate is off, skipping automatic migrations.")

        settings = config.database
        database = Database(
            url       = settings.url,
            echo      = settings.echo,
            pool_size = settings.pool_size,
        )
        await database.start()
        await database.create_all()

        # create_all only ever creates. It never alters a table that is
        # already there. This is what catches a model column that no
        # migration has reached yet, instead of leaving it to surface as
        # `no such column` from the first read that happens to run.
        await database.verify_schema()
    except DatabaseError as e:
        LOG.exception("Startup failed during database initialization")
        report.record("Database connected", False, str(e))
        raise

    tables = len(Base.metadata.tables)
    report.record("Database connected", True, f"{tables} tables")
    return database


async def _sync_content(
    database: Database,
    config:   ICollectConfig,
    report:   StartupReport,
) -> None:
    """
    Run the content sync if enabled. Logs and continues on failure:
    a broken content sync doesn't prevent the bot from starting.

    A sync that completed records `[OK]`, with its own failure count in
    the detail. Only a sync that did not complete records `[!!]`, so
    the mark keeps meaning that a step did not finish.
    """
    section = config.api.content
    if not section.sync.on_startup:
        report.record("Content synced", True, "skipped")
        return

    try:
        async with database.get_session() as session:
            content = ContentService(session, config=section)
            result  = await content.sync()
    except ContentError as e:
        LOG.error("Content sync failed on startup: %s", e)
        report.record("Content synced", False, str(e))
        return

    detail = f"{result.total_synced:,} rows"
    if result.failures:
        detail = f"{detail}, {result.failure_count} failed"

    report.record("Content synced", True, detail)


async def _build_catalog(
    database: Database,
    config:   ICollectConfig,
    report:   StartupReport,
) -> Catalog:
    """
    Build the catalog, publish it and return it.
    """
    section = config.api.content
    try:
        async with database.get_session() as session:
            content = ContentService(session, config=section)
            store   = await content.build()
    except CatalogBuildError as e:
        LOG.exception("Startup failed during catalog initialization")
        report.record("Catalog cache loaded", False, str(e))
        raise

    content.publish(store)

    cards  = len(store.cards)
    prints = len(store.prints)
    report.record(
        "Catalog cache loaded",
        True,
        f"{cards:,} cards / {prints:,} prints",
    )
    return store


def _build_pools(
    catalog,
    config: ICollectConfig,
    report: StartupReport,
) -> PoolManager:
    """
    Build and return the card pools.
    """
    try:
        pools = PoolManager.build(catalog, config.pools)
    except PoolError as e:
        LOG.exception("Startup failed during pool initialization")
        report.record("Draw pools initialized", False, str(e))
        raise

    report.record(
        "Draw pools initialized", True, f"{pools.pool_count} pools",
    )
    return pools


async def startup() -> None:
    config = _load_config()
    configure_logging(config.logging)

    report = StartupReport()
    try:
        database = await _init_database(config, report)
        await _sync_content(database, config, report)
        catalog = await _build_catalog(database, config, report)
        pools   = _build_pools(catalog, config, report)

        api = iCollectAPI(
            config   = config,
            database = database,
            pools    = pools,
        )
        bot = BotClient(
            config = config.bot,
            api    = api,
            report = report,
        )

        jobs = api.start_jobs()
        report.record(
            "API services started", True, f"{jobs} maintenance jobs",
        )
    except Exception:
        # The block still prints, with the failed step in position. On a
        # healthy boot `setup_hook` emits it, after the three bot-side
        # steps this pipeline cannot reach.
        report.emit()
        raise

    try:
        async with bot:
            LOG.debug("Starting the bot...")
            await bot.start()
    finally:
        # What replaced `cog_unload` on the three flush cogs: the final,
        # unbounded drain. A restart that skipped it drops whatever an
        # interval had buffered.
        await api.stop_jobs()


if __name__ == "__main__":
    try:
        asyncio.run(startup())
    except KeyboardInterrupt:
        LOG.info("Shutdown requested — exiting.")