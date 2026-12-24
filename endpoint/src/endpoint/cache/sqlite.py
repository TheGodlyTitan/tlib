from __future__ import annotations
from typing import Final
from threading import Lock
import sqlite3
import time

from .cache import DEFAULT_TTL


__all__ = (
    "SQLiteCache",
)


class SQLiteCache:
    """Holds entries in a SQLite table that survives a restart.

    Uses the standard library's ``sqlite3``, so it adds no dependency.
    Threads may share one store.

    Notes
    -----
    Expired rows are deleted when read rather than swept, so a table
    holding entries nothing asks for again does not shrink on its own.
    Every call blocks. An `AsyncClient` runs it on the event loop, so a
    slow disk or a locked file holds up other tasks. Wrap the store in an
    `AsyncCache` that calls it through `asyncio.to_thread` to avoid that.
    """

    SCHEMA: Final = """
        CREATE TABLE IF NOT EXISTS response_cache (
            key        TEXT PRIMARY KEY,
            value      BLOB NOT NULL,
            expires_at REAL
        )
    """

    def __init__(
        self,
        path:        str = ".endpoint_cache.db",
        default_ttl: int = DEFAULT_TTL,
    ) -> None:
        self.default_ttl = default_ttl
        self.connection  = sqlite3.connect(path, check_same_thread=False)
        self._lock       = Lock()
        self.connection.execute(self.SCHEMA)
        self.connection.commit()

    def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        with self._lock:
            row = self.connection.execute(
                "SELECT value, expires_at FROM response_cache WHERE key = ?",
                (key,),
            ).fetchone()

        if row is None:
            return None

        value, expires_at = row
        if expires_at is not None and time.time() > expires_at:
            # Not `delete`: another thread may have stored a fresh entry.
            with self._lock, self.connection:
                self.connection.execute(
                    "DELETE FROM response_cache "
                    "WHERE key = ? AND expires_at = ?",
                    (key, expires_at),
                )
            return None
        return bytes(value)

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key`.

        Parameters
        ----------
        ttl
            Seconds to keep the entry. `None` uses `default_ttl`; zero
            keeps it until it is deleted.
        """
        seconds    = self.default_ttl if ttl is None else ttl
        expires_at = time.time() + seconds if seconds else None
        with self._lock, self.connection:
            self.connection.execute(
                "INSERT OR REPLACE INTO response_cache "
                "(key, value, expires_at) VALUES (?, ?, ?)",
                (key, value, expires_at),
            )

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        with self._lock, self.connection:
            self.connection.execute(
                "DELETE FROM response_cache WHERE key = ?",
                (key,),
            )

    def clear(self) -> None:
        """Remove every entry."""
        with self._lock, self.connection:
            self.connection.execute("DELETE FROM response_cache")

    def close(self) -> None:
        """Close the underlying database connection."""
        with self._lock:
            self.connection.close()
