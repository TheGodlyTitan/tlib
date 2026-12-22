"""The local view of consumption, and the ledger that outlives the process.

Two jobs that share a counter and nothing else, exactly as
docs/reference/usage.md separates them: *enforcement* needs
``consumed`` and ``reserved`` to be right, and *tracking* answers a
caller's questions about where the requests went.

The ledger is the part that is easy to leave out and expensive to leave
out: the account endpoint may lag by thirty minutes, so a process that
restarts and trusts the server figure resumes from a count that excludes
everything it just spent. It is keyed by ``period_start``, because periods
are anchored to the account rather than to the calendar.
"""

from __future__ import annotations

import asyncio
import sqlite3
import time
from collections import Counter
from pathlib import Path
from typing import Any

from ..cache.sqlite import sqlite
from ..errors import CacheError

__all__ = ("UsageTracker",)

# A module-level reference the tests replace, exactly as the cache holds its
# ``now`` and the transport its ``sleep``.
now = time.time

# Bumped when the ledger schema changes. Its own ``meta`` row rather than
# ``PRAGMA user_version``: the cache owns a version in the same file, and one
# global slot cannot have two owners.
SCHEMA_VERSION = 1
VERSION_KEY = "usage_schema_version"

_LEDGER = """
CREATE TABLE IF NOT EXISTS scrydex_usage_ledger (
    period_start TEXT PRIMARY KEY,
    consumed INTEGER NOT NULL,
    updated_at REAL NOT NULL
)
"""
_UPSERT = (
    "INSERT OR REPLACE INTO scrydex_usage_ledger "
    "(period_start, consumed, updated_at) "
    "VALUES (?, ?, ?)"
)


class UsageTracker:
    """Counters, statistics, and the persisted ledger behind them.

    ``path`` is the cache database. ``None`` — which is what ``cache=False``
    resolves to — keeps the ledger in memory for the life of the process,
    because creating a database a caller asked not to have is the wrong
    answer to that. The limitation is documented rather than worked around.

    ``__init__`` performs no I/O; the connection opens on first use.
    """

    def __init__(self, path: Path | None = None) -> None:
        self._path = path
        self._connection: sqlite3.Connection | None = None
        self._closed = False
        # ponytail: one lock serialises the ledger, which is one row written
        # per request. A connection per operation is the upgrade if anything
        # ever measures it.
        self._lock = asyncio.Lock()

        self.period_start: str | None = None
        self.consumed = 0
        self.reserved = 0
        self.last_sync: float | None = None
        self.drift = 0

        self.requests = 0
        self.successful = 0
        self.failed = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self.endpoints: Counter[str] = Counter()
        self.seconds_total = 0.0
        self.seconds_max = 0.0

    # --- statistics ---------------------------------------------------------

    def record_request(
        self, endpoint: str, status_code: int | None, seconds: float
    ) -> None:
        """One HTTP attempt that was actually sent.

        A retry is a request, because it is a request the account may be
        billed for. ``status_code`` is ``None`` when the API never answered.
        """
        self.requests += 1
        self.endpoints[endpoint] += 1
        if status_code is not None and 200 <= status_code < 300:
            self.successful += 1
        else:
            self.failed += 1
        self.seconds_total += seconds
        self.seconds_max = max(self.seconds_max, seconds)

    def record_cache_hit(self) -> None:
        """A call served without a request. Counting it as a request makes
        the hit rate meaningless and the credit count wrong."""
        self.cache_hits += 1

    def record_cache_miss(self) -> None:
        self.cache_misses += 1

    @property
    def hit_rate(self) -> float:
        eligible = self.cache_hits + self.cache_misses
        return self.cache_hits / eligible if eligible else 0.0

    @property
    def mean_seconds(self) -> float:
        return self.seconds_total / self.requests if self.requests else 0.0

    def available(self, limit: int | None) -> int | None:
        """What is left to spend. A reservation counts as spent."""
        return None if limit is None else limit - self.consumed - self.reserved

    # --- the ledger ---------------------------------------------------------

    async def begin_period(self, period_start: str) -> None:
        """Adopt the period the endpoint reports, and resume its count.

        A period the ledger has not seen starts at zero and retires every
        other period's row. A period it has seen resumes from the figure it
        stored, which is the restart case the lag makes dangerous.
        """
        if period_start == self.period_start:
            return
        self.period_start = period_start
        self.consumed = await self._load(period_start)

    async def save(self) -> None:
        """Persist the current count. Called after every reconciliation."""
        if self._path is None or self.period_start is None:
            return
        await self._run(
            _UPSERT, (self.period_start, self.consumed, now()), commit=True
        )

    async def close(self) -> None:
        """Idempotent. An operation afterwards raises rather than reopening."""
        if self._closed:
            return
        self._closed = True
        if self._connection is not None:
            connection, self._connection = self._connection, None
            await asyncio.to_thread(connection.close)

    async def _load(self, period_start: str) -> int:
        if self._path is None:
            return 0
        rows = await self._run(
            "SELECT consumed FROM scrydex_usage_ledger WHERE period_start = ?",
            (period_start,),
        )
        # Retiring the other periods is the same transaction's business: the
        # ledger holds one period, and an old row is spent money nobody can
        # use.
        await self._run(
            "DELETE FROM scrydex_usage_ledger WHERE period_start <> ?",
            (period_start,),
            commit=True,
        )
        return int(rows[0][0]) if rows else 0

    async def _run(
        self, sql: str, parameters: tuple[Any, ...] = (), *, commit: bool = False
    ) -> list[Any]:
        if self._closed:
            raise CacheError(
                "usage ledger: the ledger is closed", operation="ledger"
            )
        async with self._lock:
            return await asyncio.to_thread(self._execute, sql, parameters, commit)

    def _execute(
        self, sql: str, parameters: tuple[Any, ...], commit: bool
    ) -> list[Any]:
        assert self._path is not None
        with sqlite.translating("ledger"):
            if self._connection is None:
                self._connection = sqlite.connect(self._path)
                _apply_schema(self._connection)
            cursor = self._connection.execute(sql, parameters)
            rows = cursor.fetchall()
            if commit:
                self._connection.commit()
            return rows

    # --- the report ---------------------------------------------------------

    def report(self, limit: int | None = None) -> str:
        """usage.md's report, rendered. No credential appears in it.

        It counts the requests that passed a reservation. The free account
        read is not one of them, which is why a report can show zero
        requests on a client that has synchronised.
        """
        lines = [
            "Scrydex Usage Report",
            "─" * 29,
            "",
            f"{'Total API Requests:':<25}{self.requests:>6,}",
            "",
        ]
        for domain, endpoints in _by_domain(self.endpoints).items():
            lines.append(f"{domain.capitalize()}:")
            for resource, count in sorted(endpoints.items()):
                lines.append(f"    {resource.capitalize() + ':':<23}{count:>4,}")
            lines.append("")

        remaining = self.available(limit)
        lines += [
            "Cache:",
            f"    {'Hits:':<23}{self.cache_hits:>4,}",
            f"    {'Misses:':<23}{self.cache_misses:>4,}",
            "",
            f"{'Cache Hit Rate:':<25}{self.hit_rate:>6.2%}",
            "",
            "Credits:",
            f"    {'Consumed:':<23}{self.consumed:>4,}",
            f"    {'Limit:':<23}{_figure(limit):>4}",
            f"    {'Remaining:':<23}{_figure(remaining):>4}",
        ]
        if self.reserved:
            lines.append(f"    {'Reserved:':<23}{self.reserved:>4,}")
        return "\n".join(lines)


def _by_domain(endpoints: Counter[str]) -> dict[str, dict[str, int]]:
    """``{"pokemon": {"cards": 850}}`` from ``pokemon/cards`` keys.

    The key is the resource's own, and its first segment is the domain —
    the same shape the cache key uses, for the same reason.
    """
    grouped: dict[str, dict[str, int]] = {}
    for endpoint, count in endpoints.items():
        domain, _, resource = endpoint.partition("/")
        grouped.setdefault(domain, {})[resource or domain] = count
    return grouped


def _figure(value: int | None) -> str:
    """An unknown limit is reported as unknown rather than as a number."""
    return f"{value:,}" if value is not None else "none"


def _apply_schema(connection: sqlite3.Connection) -> None:
    """Absent, create; equal, use; anything else, rebuild.

    ``sqlite.connect`` has already created ``meta`` and the cache's own
    tables, so this adds one table and one version row to a file that
    already exists.
    """
    row = connection.execute(
        "SELECT value FROM scrydex_metadata WHERE key = ?", (VERSION_KEY,)
    ).fetchone()
    found = row[0] if row else None
    if found is not None and found != str(SCHEMA_VERSION):
        connection.execute("DROP TABLE IF EXISTS scrydex_usage_ledger")
    connection.execute(_LEDGER)
    if found != str(SCHEMA_VERSION):
        connection.execute(
            "INSERT OR REPLACE INTO scrydex_metadata (key, value) VALUES (?, ?)",
            (VERSION_KEY, str(SCHEMA_VERSION)),
        )
    connection.commit()
