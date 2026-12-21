"""Holds the response-cache contract and the two built-in stores.

A cache here maps a request key to response bytes with a time to live,
and that is its whole scope. A response cache is keyed by method, URL,
parameters and headers, credentials included, and answers only an exact
repeat. A data store holds
normalised rows an SDK queries, filters and sorts. Endpoint owns the
first and never the second.

A client given one uses it to revalidate: a GET response carrying an
``ETag`` is stored, and the next identical GET sends that ``ETag``. The
stored body is used only when the API answers 304, so nothing stale is
ever returned.

Not implemented, and not planned here: ``Cache-Control`` semantics,
``Vary`` handling and negative caching. An SDK needing RFC 9111 should
reach for ``hishel`` instead.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol, Final
from hashlib import sha256
import json
import sqlite3
import time

if TYPE_CHECKING:
    from .messages import Request


__all__ = (
    "DEFAULT_TTL",
    "MemoryCache",
    "SQLiteCache",
    "request_key",
    "AsyncCache",
    "Cache",
)


DEFAULT_TTL = 300
"""Seconds an entry lives when neither the caller nor the store says."""


def request_key(request: Request) -> str:
    """Return the cache key for one request.

    Built from the method, URL, query parameters and headers of a signed
    request, so two callers with different credentials never share an
    entry. Neither the order of differently named parameters nor the
    casing of a header name matters. The key is a digest, and holds no
    credential in readable form.

    Notes
    -----
    A header or signature that changes on every call gives every call a
    key of its own, so nothing it stores is reused.
    """
    params  = sorted(request.params, key=lambda pair: pair[0])
    headers = sorted((k.lower(), v) for k, v in request.headers.items())
    raw     = json.dumps([request.method, request.url, params, headers])
    return sha256(raw.encode("utf-8")).hexdigest()


@runtime_checkable
class Cache(Protocol):
    """Stores response bytes against a key, blocking on each call.

    Structural, so a Django, Redis or diskcache adapter satisfies it
    without importing anything from this package.
    """

    def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        ...

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key` for `ttl` seconds."""
        ...

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        ...

    def clear(self) -> None:
        """Remove every entry."""
        ...


@runtime_checkable
class AsyncCache(Protocol):
    """The awaited twin of `Cache`, for a store reached over a socket."""

    async def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        ...

    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key` for `ttl` seconds."""
        ...

    async def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        ...

    async def clear(self) -> None:
        """Remove every entry."""
        ...


class MemoryCache:
    """Holds entries in a dictionary for the life of the process.

    Notes
    -----
    Unbounded: nothing evicts an entry before its time to live expires,
    so a long-lived client caching many distinct requests grows without
    limit.
    """

    def __init__(self, default_ttl: int = DEFAULT_TTL) -> None:
        self.default_ttl = default_ttl
        self.store: dict[str, tuple[bytes, float | None]] = {}

    def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        entry = self.store.get(key)
        if entry is None:
            return None

        value, expires_at = entry
        if expires_at is not None and time.monotonic() > expires_at:
            del self.store[key]
            return None
        return value

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key`.

        Parameters
        ----------
        ttl
            Seconds to keep the entry. `None` uses `default_ttl`; zero
            keeps it until the process ends.
        """
        seconds    = self.default_ttl if ttl is None else ttl
        expires_at = time.monotonic() + seconds if seconds else None
        self.store[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        self.store.pop(key, None)

    def clear(self) -> None:
        """Remove every entry."""
        self.store.clear()

    def __len__(self) -> int:
        return len(self.store)


class SQLiteCache:
    """Holds entries in a SQLite table that survives a restart.

    Uses the standard library's ``sqlite3``, so it adds no dependency.

    Notes
    -----
    Expired rows are deleted when read rather than swept, so a table
    holding entries nothing asks for again does not shrink on its own.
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
        self.connection.execute(self.SCHEMA)
        self.connection.commit()

    def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        row = self.connection.execute(
            "SELECT value, expires_at FROM response_cache WHERE key = ?",
            (key,),
        ).fetchone()

        if row is None:
            return None

        value, expires_at = row
        if expires_at is not None and time.time() > expires_at:
            self.delete(key)
            return None
        return bytes(value)

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key` for `ttl` seconds."""
        seconds    = self.default_ttl if ttl is None else ttl
        expires_at = time.time() + seconds if seconds else None
        self.connection.execute(
            "INSERT OR REPLACE INTO response_cache (key, value, expires_at) "
            "VALUES (?, ?, ?)",
            (key, value, expires_at),
        )
        self.connection.commit()

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        self.connection.execute(
            "DELETE FROM response_cache WHERE key = ?",
            (key,),
        )
        self.connection.commit()

    def clear(self) -> None:
        """Remove every entry."""
        self.connection.execute("DELETE FROM response_cache")
        self.connection.commit()

    def close(self) -> None:
        """Close the underlying database connection."""
        self.connection.close()
