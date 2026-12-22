"""The database file: where it goes, what shape it has, and its version.

Everything in this module that can raise ``sqlite3.Error`` or ``OSError``
re-raises it as a :class:`~scrydex.errors.CacheError` with its cause
attached, so nothing below the SDK's own exception root escapes the cache.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from ..errors import CacheError

__all__ = (
    "SCHEMA_VERSION", 
    "connect", 
    "translating"
)

# Bumped when the schema changes. What an unrecognised version rebuilds is
# the *derived* tables; ``scrydex_records`` is migrated or left alone,
# because a seeded dataset cannot be re-fetched for nothing.
#
# 2 — the cache key gained its API version segment, rewritten in place by
#     ``_add_the_api_version``.
SCHEMA_VERSION = 2
VERSION_KEY = "cache_schema_version"

_RECORDS = """
CREATE TABLE IF NOT EXISTS scrydex_records (
    key TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    tier TEXT NOT NULL,
    fetched_at REAL NOT NULL,
    expires_at REAL,
    schema_version INTEGER NOT NULL
)
"""
_META = (
    "CREATE TABLE IF NOT EXISTS scrydex_metadata "
    "(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
)
# One row per scope. What the API said about a collection and when it last
# said it; how much of it is local is counted from the rows themselves, so
# there is nothing here to fall out of step with them.
_COVERAGE = """
CREATE TABLE IF NOT EXISTS scrydex_coverage (
    domain TEXT NOT NULL,
    resource TEXT NOT NULL,
    api_version TEXT NOT NULL,
    language_code TEXT NOT NULL,
    scope TEXT NOT NULL,
    total_count INTEGER,
    pages_total INTEGER,
    first_seen REAL NOT NULL,
    last_checked REAL NOT NULL,
    PRIMARY KEY (domain, resource, api_version, language_code, scope)
)
"""

# The tables this schema owns outright. Everything else named ``scrydex_%``
# is either another owner's — the usage ledger — or derived from the
# records, and ``_derived`` below is what tells the two apart.
_OWNED = ("scrydex_records", "scrydex_metadata", "scrydex_coverage")
_FOREIGN = ("scrydex_usage_ledger",)

# Resolved once. The cache is never written inside the installed package:
# an SDK that writes to its own site-packages breaks on reinstall and on a
# read-only install.
_PACKAGE = Path(__file__).parents[2].resolve()


@contextmanager
def translating(operation: str) -> Iterator[None]:
    """Turn any ``sqlite3.Error`` into a ``CacheError`` naming the operation."""
    try:
        yield
    except sqlite3.Error as exc:
        raise CacheError(
            f"cache {operation} failed: {exc}", operation=operation
        ) from exc


def connect(path: Path) -> sqlite3.Connection:
    """Open the database at ``path``, creating its directory and schema.

    This is the only layer that needs the directory to exist, so it is the
    only layer that creates it — which covers the default ``platformdirs``
    path as well as a custom one.
    """
    path = path.expanduser().resolve()
    if path.is_relative_to(_PACKAGE):
        raise CacheError(
            f"the cache may not be written inside the installed package: {path}",
            operation="connect",
        )

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CacheError(
            f"cannot create the cache directory {path.parent}: {exc}",
            operation="connect",
        ) from exc

    with translating("connect"):
        # check_same_thread=False: CacheManager drives this from
        # asyncio.to_thread, under its own lock.
        connection = sqlite3.connect(path, check_same_thread=False)

    try:
        with translating("connect"):
            connection.execute("PRAGMA journal_mode=WAL")  # persists in the file
            connection.execute("PRAGMA synchronous=NORMAL")
            # What turns a second writer from an OperationalError into a wait.
            connection.execute("PRAGMA busy_timeout=5000")
            _apply_schema(connection)
    except CacheError:
        connection.close()
        raise
    return connection


def _derived(connection: sqlite3.Connection) -> list[str]:
    """The entity tables, read off the database rather than declared here.

    An entity table is named by a domain model and created on first write,
    so the cache backend cannot hold a list of them — and does not need
    one. Anything named ``scrydex_%`` that is neither this schema's nor the
    ledger's is a projection over the records, which is precisely the set
    that is safe to drop and rebuild.
    """
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name LIKE 'scrydex_%'"
    ).fetchall()
    return [
        name for (name,) in rows if name not in _OWNED and name not in _FOREIGN
    ]


def _apply_schema(connection: sqlite3.Connection) -> None:
    """Absent, create; equal, use; anything else, rebuild what is derived.

    The version is a ``meta`` row rather than ``PRAGMA user_version``
    because the usage ledger shares this file and one global version slot
    would have two owners.

    **``scrydex_records`` is never dropped automatically.** The rule this
    replaces rebuilt it on an unrecognised version, on the reasoning that
    "the contents can be re-fetched" — true of a handful of recent
    lookups, and a 481-credit loss once the cache holds a seeded dataset.
    What a rebuild drops is the derived tables, which cost nothing because
    ``CacheManager.reindex()`` rebuilds them from the records. Flagged as
    open question C of the database upgrade proposal and settled there.
    """
    connection.execute(_META)
    row = connection.execute(
        "SELECT value FROM scrydex_metadata WHERE key = ?", (VERSION_KEY,)
    ).fetchone()
    found = row[0] if row else None

    if found is not None and found != str(SCHEMA_VERSION):
        if found == "1":
            _add_the_api_version(connection)
        for table in _derived(connection):
            connection.execute(f"DROP TABLE IF EXISTS {table}")
    connection.execute(_RECORDS)
    connection.execute(_COVERAGE)
    if found != str(SCHEMA_VERSION):
        connection.execute(
            "INSERT OR REPLACE INTO scrydex_metadata (key, value) VALUES (?, ?)",
            (VERSION_KEY, str(SCHEMA_VERSION)),
        )
    connection.commit()


def _add_the_api_version(connection: sqlite3.Connection) -> None:
    """Schema 1 to 2: ``pokemon/cards`` becomes ``pokemon/v1/cards``.

    The one breaking change of the database upgrade, and deterministic
    exactly while ``v1`` is the only version any resource declares — every
    key schema 1 ever wrote was written by a resource whose path says
    ``v1``, so the segment it dropped can be put back without asking
    anything. No row is deleted and no credit is spent.

    The guard is the second segment: a key already carrying a version is
    left alone, so running this twice changes nothing.
    """
    connection.execute(
        "UPDATE scrydex_records SET key = "
        "  substr(key, 1, instr(key, '/')) || 'v1/' "
        "  || substr(key, instr(key, '/') + 1) "
        "WHERE instr(key, '/') > 0 "
        "  AND substr(key, instr(key, '/') + 1, 3) != 'v1/'"
    )
