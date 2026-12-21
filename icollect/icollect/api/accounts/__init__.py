"""
Accounts
~~~~~~~~
The account lifecycle and the status the rest of the game gates on:
registration, restoration, deletion, retention, and bans. Every feature
that asks "may this player act" reaches the answer through here.

Reads `icollect.database` and `icollect.api.economy`, and nothing above
them, discord.py included. The commands, checks and the retention task
live in `icollect.bot.cogs.accounts`, which is this package's Discord
half: nothing here knows what a cog, an embed or an icon is.

`status_cache()` returns the one `StatusCache` this process shares,
module-level because the account checks are free functions and several
services reach it from their own constructors. `iCollectAPI` calls
`configure_cache`; until then the cache is disabled and stores nothing,
so importing this package changes no behaviour.
"""
from __future__ import annotations

from .config import (
    RegistrationConfig,
    StatusCacheConfig,
    AccountsAPIConfig,
    AutoPurgeConfig,
    DeletionConfig,
)
from .status import AccountStatus
from .errors import *
from .cache import (
    StatusCache,
    CacheStats,
)
from .service import AccountService
from .purge_report import PurgeReport


__version__ = "1.0.0"
__all__ = (
    "RegistrationConfig",
    "StatusCacheConfig",
    "AccountsAPIConfig",
    "AutoPurgeConfig",
    "DeletionConfig",
    "AccountStatus",
    "AccountService",
    "StatusCache",
    "CacheStats",
    "PurgeReport",
    "status_cache",
    "configure_cache",
)


# ── Shared State ──────────────────────────────────────────────────────────────

_STATUS_CACHE = StatusCache(enabled=False)


def status_cache() -> StatusCache:
    """
    Return the status cache this process shares.

    Disabled until `configure_cache` runs, so every lookup misses and
    the caller reads the database instead.
    """
    return _STATUS_CACHE


def configure_cache(config: StatusCacheConfig, /) -> StatusCache:
    """
    Replace the shared cache with one built from config.

    For `iCollectAPI.__init__` only. The cache is replaced rather than
    mutated, so a second call orphans whatever the first one handed out
    and discards every cached status.

    Parameters
    ----------
    config : `StatusCacheConfig`
        The `accounts.cache` section.
    """
    global _STATUS_CACHE
    _STATUS_CACHE = StatusCache(
        ttl         = config.ttl_seconds,
        max_entries = config.max_entries,
        enabled     = config.enabled,
    )
    return _STATUS_CACHE
