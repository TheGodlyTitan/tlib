from __future__ import annotations

import pytest

from api.accounts import (
    AccountStatus,
    StatusCache,
)


PLAYER_ID = 500_001


# ── Construction ──────────────────────────────────────────────────────────────

def test_the_constructor_honours_every_field() -> None:
    # `from_config` was deleted in phase 4: it translated a
    # `StatusCacheConfig` onto a constructor that already took the three
    # values, so `configure_cache` unpacks the section itself now.
    cache = StatusCache(ttl=12.5, max_entries=7, enabled=True)

    assert cache.enabled is True
    assert cache._ttl == 12.5
    assert cache._max_entries == 7


def test_a_disabled_cache_is_still_a_real_object() -> None:
    # So no caller has to handle None.
    cache = StatusCache(ttl=30.0, max_entries=10, enabled=False)

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)

    assert cache.get(PLAYER_ID) is None
    assert cache.size == 0


# ── Lookup ────────────────────────────────────────────────────────────────────

def test_a_stored_status_reads_back() -> None:
    cache = StatusCache()

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)

    assert cache.get(PLAYER_ID) is AccountStatus.ACTIVE


def test_an_unknown_player_is_a_miss() -> None:
    assert StatusCache().get(PLAYER_ID) is None


def test_setting_twice_replaces_the_status() -> None:
    cache = StatusCache()

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)
    cache.set(PLAYER_ID, AccountStatus.DELETED)

    assert cache.get(PLAYER_ID) is AccountStatus.DELETED
    assert cache.size == 1


def test_players_are_cached_independently() -> None:
    cache = StatusCache()

    cache.set(1, AccountStatus.ACTIVE)
    cache.set(2, AccountStatus.BANNED)

    assert cache.get(1) is AccountStatus.ACTIVE
    assert cache.get(2) is AccountStatus.BANNED


@pytest.mark.parametrize("status", list(AccountStatus))
def test_every_status_round_trips(status: AccountStatus) -> None:
    # Including NONE, which is a real answer worth caching — an unregistered
    # user running commands is exactly the case that hits the database
    # hardest otherwise.
    cache = StatusCache()

    cache.set(PLAYER_ID, status)

    assert cache.get(PLAYER_ID) is status


# ── Expiry ────────────────────────────────────────────────────────────────────

def test_an_expired_entry_is_a_miss(monkeypatch) -> None:
    cache = StatusCache(ttl=10.0)

    # One reading for the `set`, one for the `get` — fifteen seconds later
    # against a ten second TTL.
    clock = iter([100.0, 115.0])
    monkeypatch.setattr(
        "api.accounts.cache.time.monotonic", lambda: next(clock)
    )

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)

    assert cache.get(PLAYER_ID) is None


def test_an_entry_inside_its_ttl_is_a_hit(monkeypatch) -> None:
    cache = StatusCache(ttl=10.0)

    clock = iter([100.0, 105.0])
    monkeypatch.setattr(
        "api.accounts.cache.time.monotonic", lambda: next(clock)
    )

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)

    assert cache.get(PLAYER_ID) is AccountStatus.ACTIVE


def test_reading_an_expired_entry_drops_it(monkeypatch) -> None:
    # Otherwise a player whose status is read often but never written would
    # keep a dead entry alive indefinitely.
    cache = StatusCache(ttl=10.0)

    clock = iter([100.0, 115.0])
    monkeypatch.setattr(
        "api.accounts.cache.time.monotonic", lambda: next(clock)
    )

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)
    cache.get(PLAYER_ID)

    assert cache.size == 0


def test_expiry_uses_the_monotonic_clock() -> None:
    # Not the wall clock, so a system clock change cannot expire a live
    # entry or revive a dead one.
    cache = StatusCache(ttl=0.0)

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)

    assert cache.get(PLAYER_ID) is None


# ── Invalidation ──────────────────────────────────────────────────────────────

def test_invalidate_forgets_one_player() -> None:
    cache = StatusCache()
    cache.set(1, AccountStatus.ACTIVE)
    cache.set(2, AccountStatus.ACTIVE)

    cache.invalidate(1)

    assert cache.get(1) is None
    assert cache.get(2) is AccountStatus.ACTIVE


def test_invalidating_an_uncached_player_is_a_noop() -> None:
    # So a caller never has to check first.
    StatusCache().invalidate(PLAYER_ID)


def test_clear_forgets_everything() -> None:
    cache = StatusCache()
    cache.set(1, AccountStatus.ACTIVE)
    cache.set(2, AccountStatus.ACTIVE)

    cache.clear()

    assert cache.size == 0


# ── Capacity ──────────────────────────────────────────────────────────────────

def test_the_cache_stays_within_max_entries() -> None:
    cache = StatusCache(max_entries=3)

    for player_id in range(10):
        cache.set(player_id, AccountStatus.ACTIVE)

    assert cache.size <= 3


def test_eviction_drops_the_oldest_when_nothing_has_expired() -> None:
    cache = StatusCache(ttl=300.0, max_entries=2)

    cache.set(1, AccountStatus.ACTIVE)
    cache.set(2, AccountStatus.ACTIVE)
    cache.set(3, AccountStatus.ACTIVE)

    assert cache.get(1) is None
    assert cache.get(3) is AccountStatus.ACTIVE


def test_eviction_prefers_expired_entries(monkeypatch) -> None:
    # Expired entries cost nothing to lose, so a live entry is only
    # sacrificed when there are none.
    cache = StatusCache(ttl=10.0, max_entries=2)

    now = 100.0
    monkeypatch.setattr(
        "api.accounts.cache.time.monotonic", lambda: now
    )
    cache.set(1, AccountStatus.ACTIVE)

    now = 120.0
    cache.set(2, AccountStatus.ACTIVE)
    cache.set(3, AccountStatus.ACTIVE)

    assert cache.size == 2
    assert cache.stats.evictions == 0


def test_updating_an_existing_player_does_not_evict() -> None:
    cache = StatusCache(max_entries=1)

    cache.set(PLAYER_ID, AccountStatus.ACTIVE)
    cache.set(PLAYER_ID, AccountStatus.DELETED)

    assert cache.get(PLAYER_ID) is AccountStatus.DELETED


# ── Stats ─────────────────────────────────────────────────────────────────────

def test_hits_and_misses_are_counted() -> None:
    cache = StatusCache()
    cache.set(PLAYER_ID, AccountStatus.ACTIVE)

    cache.get(PLAYER_ID)
    cache.get(PLAYER_ID)
    cache.get(999)

    assert cache.stats.hits == 2
    assert cache.stats.misses == 1
    assert cache.stats.lookups == 3


def test_the_hit_rate_is_a_fraction_of_lookups() -> None:
    cache = StatusCache()
    cache.set(PLAYER_ID, AccountStatus.ACTIVE)

    cache.get(PLAYER_ID)
    cache.get(999)

    assert cache.stats.hit_rate == 0.5


def test_the_hit_rate_is_zero_before_any_lookup() -> None:
    # Rather than a ZeroDivisionError from a stats line in a log.
    assert StatusCache().stats.hit_rate == 0.0


def test_a_disabled_cache_counts_nothing() -> None:
    cache = StatusCache(enabled=False)

    cache.get(PLAYER_ID)

    assert cache.stats.lookups == 0
