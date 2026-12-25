from __future__ import annotations

from pydantic import BaseModel


class DatabaseConfig(BaseModel):
    """
    Database connection, engine, and sync configuration.

    `url` comes from the ICOLLECT_DATABASE_URL environment variable — never
    written to YAML, since it typically embeds credentials. All other
    fields are structural and loaded from config/database.yml.

    Attributes
    ----------
    url : `str`
        The database connection string.
    pool_size : `int`
        Number of connections to keep open in the connection pool.
    echo : `bool`
        Whether SQLAlchemy should log all emitted SQL statements.
    auto_migrate : `bool`
        Whether to automatically apply pending Alembic migrations at
        bot startup. If False, migrations must be applied manually
        via `alembic upgrade head` before starting the bot.
    """

    url:          str
    pool_size:    int
    echo:         bool
    auto_migrate: bool
