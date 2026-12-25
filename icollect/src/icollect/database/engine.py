from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    AsyncSession,
    create_async_engine,
)
from sqlalchemy import (
    event, 
    text
)

from .errors import (
    DatabaseConnectionError,
    MissingDatabaseDriver,
    InvalidDatabaseURL,
)
from .schema import compare_schema

if TYPE_CHECKING:
    from .types import (
        AsyncSession,
        SessionMaker,
        AsyncEngine,
    )


LOG = logging.getLogger(__name__)


class Database:
    """
    Owns the async engine and session factory as one unit.

    Construct with the connection values, then call `start()` to build
    the engine, verify connectivity, and prepare the session factory
    before use.

    Takes values rather than a `DatabaseConfig`
    -------------------------------------------
    Built once at boot and never re-read, so holding the model would
    buy nothing and cost every caller a validated model to construct
    one. A test, a migration script and a second client each have a URL
    without having a config file.

    Parameters
    ----------
    url : `str`
        The connection string. Carries credentials, so it comes from
        the environment rather than a config file.
    echo : `bool`
        Whether SQLAlchemy logs every statement it emits.
    pool_size : `int`
        How many connections to keep open.

    Attributes
    ----------
    engine : `AsyncEngine` | `None`
        The engine, or None before `start()`.
    sessionmaker : `SessionMaker` | `None`
        The session factory, or None before `start()`.
    """

    def __init__(
        self,
        *,
        url:       str,
        echo:      bool = False,
        pool_size: int  = 5,
    ) -> None:
        self._url       = url
        self._echo      = echo
        self._pool_size = pool_size

        self.engine:       AsyncEngine | None = None
        self.sessionmaker: SessionMaker | None = None

    async def start(self) -> None:
        """
        Build the engine, verify connectivity, and prepare the
        session factory. Must be called once before the database is
        used for anything else.

        Raises
        ------
        `InvalidDatabaseURL`
            If the URL is malformed or unparseable.
        `MissingDatabaseDriver`
            If the URL specifies a driver that isn't installed.
        `DatabaseConnectionError`
            If the database is unreachable despite valid config.
        """
        try:
            self.engine = create_async_engine(
                url       = self._url,
                echo      = self._echo,
                pool_size = self._pool_size,
            )
            
            @event.listens_for(self.engine.sync_engine, "connect")
            def _enable_foreign_keys(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()
                
        except ArgumentError as e:
            raise InvalidDatabaseURL(self._url, str(e)) from e
        except ModuleNotFoundError as e:
            raise MissingDatabaseDriver(str(e)) from e

        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except Exception as e:
            raise DatabaseConnectionError(f"Could not connect to database: {e}") from e

        self.sessionmaker = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        LOG.debug("Database connected.")

    async def dispose(self) -> None:
        """Close all pooled connections. Call once, on shutdown."""
        if self.engine is None:
            return
        LOG.info("Disposing database engine...")
        await self.engine.dispose()
        
    async def create_all(self) -> None:
        """
        Create all tables from `Base.metadata` directly, bypassing
        Alembic.

        This is a dev/testing convenience only — production and any
        environment with real data should use Alembic migrations
        (`alembic upgrade head`) instead, since this method has no
        concept of migration history and will not alter existing
        tables to match future model changes.

        Must be called after `start()`.
        """
        if self.engine is None:
            raise RuntimeError("Database.start() must be called before create_all().")

        from database.models import Base

        LOG.debug("Creating all tables from Base.metadata...")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        LOG.debug("Tables created.")

    async def verify_schema(self) -> None:
        """
        Check the live schema against `Base.metadata` and refuse to
        continue if the models declare anything the database lacks.

        `create_all()` cannot close this gap: it only creates tables that
        are absent, so a column added to a model after the database was
        first built never reaches an existing table. Without this check
        the first query touching that model fails with a bare
        `no such column`, from somewhere far away from the cause.

        Call after `create_all()`.

        Raises
        ------
        `SchemaDriftError`
            If a declared table or column is missing from the database.
        """
        if self.engine is None:
            raise RuntimeError("Database.start() must be called before verify_schema().")

        async with self.engine.connect() as conn:
            drift = await conn.run_sync(compare_schema)

        drift.raise_if_drifted()
        LOG.debug("Schema verified against models.")
        
    def get_session(self) -> AsyncSession:
        """
        Create a new database session.

        Returns an async context manager; callers are responsible for
        opening/closing it via `async with database.get_session() as session:`.
        Centralizes session creation so callers don't depend directly on
        the underlying sessionmaker.
        """
        return self.sessionmaker()