from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import logging
import time

from .status import AccountStatus

if TYPE_CHECKING:
    from lib.types import PlayerID


__all__ = (
    "StatusCache",
    "CacheStats",
)


LOG = logging.getLogger(__name__)


@dataclass(slots=True)
class CacheStats:
    """
    Hit counters for one cache's lifetime.

    Attributes
    ----------
    hits : `int`
        Lookups answered from memory.
    misses : `int`
        Lookups that had to go to the database.
    evictions : `int`
        Entries dropped to stay under `max_entries`. Entries that merely
        expired are not counted.
    """

    hits:      int = 0
    misses:    int = 0
    evictions: int = 0

    @property
    def lookups(self) -> int:
        """Total lookups, hit or miss."""
        return self.hits + self.misses

    @property
    def hit_rate(self) -> float:
        """Share of lookups answered from memory, 0.0 to 1.0."""
        if not self.lookups:
            return 0.0
        return self.hits / self.lookups


class StatusCache:
    """
    Short-lived in-memory map of player ID to `AccountStatus`.

    Correctness rests on one rule: every write that can change a status
    invalidates it. `AccountService` owns that, invalidating on
    register, restore, unregister, purge and ban. A status changed
    outside the service stays wrong until its TTL expires.

    Holds one enum per player and nothing else — never a model instance.
    Process-local, and safe for one process only.
    """

    __slots__ = ("_ttl", "_max_entries", "_enabled", "_entries", "_stats")

    def __init__(
        self,
        *,
        ttl:         float = 30.0,
        max_entries: int   = 10_000,
        enabled:     bool  = True,
    ) -> None:
        self._ttl         = ttl
        self._max_entries = max_entries
        self._enabled     = enabled
        # player_id -> (status, monotonic deadline)
        self._entries: dict[PlayerID, tuple[AccountStatus, float]] = {}
        self._stats = CacheStats()

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def enabled(self) -> bool:
        """Whether this cache stores anything."""
        return self._enabled

    @property
    def size(self) -> int:
        """
        Entries currently held, expired ones included.

        Expiry is lazy, so this is a memory figure rather than a
        count of usable answers.
        """
        return len(self._entries)

    @property
    def stats(self) -> CacheStats:
        """Hit counters for this cache's lifetime."""
        return self._stats

    # ── Lookup ────────────────────────────────────────────────────────────────

    def get(self, player_id: PlayerID, /) -> AccountStatus | None:
        """
        Return a player's cached status, if one is still usable.

        Returns
        -------
        `AccountStatus` | `None`
            The cached status, or `None` on a miss — never cached,
            expired, or caching disabled, which a caller treats alike.
        """
        if not self._enabled:
            return None

        entry = self._entries.get(player_id)
        if entry is None:
            self._stats.misses += 1
            return None

        status, deadline = entry
        if time.monotonic() >= deadline:
            # Drop it rather than leave it: a player whose status is read
            # often but never written would otherwise keep a dead entry
            # alive indefinitely.
            del self._entries[player_id]
            self._stats.misses += 1
            return None

        self._stats.hits += 1
        return status

    def set(self, player_id: PlayerID, status: AccountStatus, /) -> None:
        """
        Cache a player's status for one TTL.

        A no-op while caching is disabled, and evicts to stay within
        `max_entries`.
        """
        if not self._enabled:
            return

        if (
            len(self._entries) >= self._max_entries
            and player_id not in self._entries
        ):
            self._evict()

        self._entries[player_id] = (status, time.monotonic() + self._ttl)

    # ── Invalidation ──────────────────────────────────────────────────────────

    def invalidate(self, player_id: PlayerID, /) -> None:
        """
        Forget a player's cached status.

        Called by `AccountService` after every write that could change it.
        Invalidating something that was never cached is a no-op, so a 
        caller never has to check first.
        """
        self._entries.pop(player_id, None)

    def clear(self) -> None:
        """
        Forget every cached status.

        For a config reload or a test, not for any request path.
        """
        self._entries.clear()

    # ── Internals ─────────────────────────────────────────────────────────────

    def _evict(self) -> None:
        """
        Make room for a new entry.

        Drops every expired entry, and only if none had expired
        drops the oldest written entry, counted as an eviction.
        """
        now = time.monotonic()
        expired = [
            player_id
            for player_id, (_, deadline) in self._entries.items()
            if now >= deadline
        ]
        for player_id in expired:
            del self._entries[player_id]

        if expired:
            return

        oldest = next(iter(self._entries), None)
        if oldest is not None:
            del self._entries[oldest]
            self._stats.evictions += 1
            LOG.debug(
                "Status cache at capacity (%d) — evicted player %s.",
                self._max_entries,
                oldest,
            )
