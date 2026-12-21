"""
What `api.accounts` promises the five extensions that import it.

The lifecycle lives here and the cogs live in
`bot.cogs.accounts`. These pin the half of that split a
caller depends on: the names on the package surface, the one Discord
symbol the errors are allowed to need, and the shared cache being inert
until the extension configures it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import subprocess
import sys

import pytest

from api import accounts
from api.accounts.errors import AccountError

if TYPE_CHECKING:
    from typing import Mapping


# ── Public Surface ────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "name",
    [
        "AccountService",
        "AccountStatus",
        "StatusCache",
        "CacheStats",
        "PurgeReport",
        "StatusCacheConfig",
        "status_cache",
        "configure_cache",
    ],
)
def test_the_package_exports_what_its_callers_import(name: str) -> None:
    assert hasattr(accounts, name), name


@pytest.mark.parametrize(
    "name",
    [
        "AccountError",
        "RegistrationClosedError",
        "DeletionClosedError",
        "RestorationClosedError",
        "AccountStatusError",
        "NotRegisteredError",
        "AlreadyRegisteredError",
        "RestoreRequiredError",
        "AccountBannedError",
    ],
)
def test_every_error_reaches_the_package_surface(name: str) -> None:
    """
    `__init__` re-exports these with `from .errors import *`.

    An error missing from `errors.__all__` would silently never reach
    the surface, and an `__all__` naming something that does not exist
    breaks `from api.accounts import *` outright.
    """
    assert hasattr(accounts, name), name


def test_every_account_error_shares_a_base() -> None:
    # So a caller can catch the whole family wholesale.
    for name in (
        "RegistrationClosedError",
        "DeletionClosedError",
        "RestorationClosedError",
        "NotRegisteredError",
        "AlreadyRegisteredError",
        "RestoreRequiredError",
        "AccountBannedError",
    ):
        assert issubclass(getattr(accounts, name), AccountError), name


# ── Layering ──────────────────────────────────────────────────────────────────

def test_importing_the_package_pulls_in_no_cog_or_bot_module(
    import_deltas: Mapping[str, list[str]],
) -> None:
    """
    The whole point of the split, asserted on the import graph.

    Before it, importing any accounts submodule ran the extension's
    `__init__`, which reached `error_resolver`, its embeds and
    `bot.icons`: 160 `icollect` modules to construct a service
    over a session. Read off the batched probe because this suite has
    already imported the cogs by the time it gets here, and the
    probe's interpreter has not.
    """
    loaded = [
        key
        for key in import_deltas["api.accounts"]
        if key.startswith(("bot", "bot.cogs"))
    ]

    assert loaded == [], loaded


def test_the_package_needs_no_cog_framework(
    import_deltas: Mapping[str, list[str]],
) -> None:
    """
    The one Discord dependency is `app_commands.CheckFailure`.

    `AccountStatusError` keeps it as a base because the account checks
    raise these from a check predicate, and discord.py routes a
    `CheckFailure` differently from anything else. That makes `discord`
    importable from here, so the useful line to hold is the next one in:
    `discord.ext.commands` is the cog framework, and a package that
    never defines a cog has no business loading it.
    """
    assert "discord.ext.commands" not in import_deltas["api.accounts"]


# ── Shared State ──────────────────────────────────────────────────────────────

def test_the_shared_cache_starts_disabled() -> None:
    # Still its own interpreter, because this reads an object's state
    # rather than a module list, and the batched probe reports only the
    # latter. Importing the package must change no behaviour: until
    # `configure_cache` builds one from config, the shared cache stores
    # nothing, so a status cached with nothing around to invalidate it is
    # not possible.
    code = (
        "import icollect, api.accounts as a;"
        "print(a.status_cache().enabled)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True,
    )

    assert result.stdout.strip() == "False"


def test_configure_cache_replaces_what_status_cache_returns() -> None:
    before = accounts.status_cache()

    built = accounts.configure_cache(
        accounts.StatusCacheConfig(
            enabled     = True,
            ttl_seconds = 99.0,
            max_entries = 7,
        )
    )

    assert accounts.status_cache() is built
    assert built is not before
    assert built.enabled is True
    assert built._ttl == 99.0


def test_configure_cache_does_not_carry_entries_across(
) -> None:
    # Replaced rather than mutated, so a reload cannot leave statuses
    # cached under the previous TTL.
    accounts.configure_cache(
        accounts.StatusCacheConfig(
            enabled=True, ttl_seconds=300.0, max_entries=100
        )
    )
    accounts.status_cache().set(500_001, accounts.AccountStatus.ACTIVE)

    accounts.configure_cache(
        accounts.StatusCacheConfig(
            enabled=True, ttl_seconds=300.0, max_entries=100
        )
    )

    assert accounts.status_cache().get(500_001) is None
