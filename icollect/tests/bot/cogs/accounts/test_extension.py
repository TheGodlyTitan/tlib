from __future__ import annotations
from typing import TYPE_CHECKING
import inspect

import pytest

import bot.cogs.accounts as accounts
from api.accounts import status_cache
from bot.cogs.accounts.commands import AccountCommands
from api.accounts.errors import (
    AlreadyRegisteredError,
    RestorationClosedError,
    RegistrationClosedError,
    RestoreRequiredError,
    DeletionClosedError,
    AccountBannedError,
    NotRegisteredError,
    AccountError,
)

if TYPE_CHECKING:
    from database.types import AsyncSession


# ── Setup ─────────────────────────────────────────────────────────────────────

def test_the_package_is_a_loadable_extension() -> None:
    # ExtensionLoader discovers any immediate subpackage of `extensions`
    # exposing `async def setup(bot)`, and logs a warning for one that has a
    # `setup` which is not a coroutine function. Both halves matter, so both
    # are asserted.
    assert inspect.iscoroutinefunction(accounts.setup)

    parameters = list(inspect.signature(accounts.setup).parameters)
    assert parameters == ["bot"]


async def test_setup_adds_the_commands_cog(
    session: AsyncSession,
) -> None:
    # One cog, since the retention sweep became a maintenance job.
    from .conftest import build_config, FakeBot

    bot = FakeBot(session, build_config())

    await accounts.setup(bot)

    added = {type(cog) for cog in bot.cogs_added}
    assert added == {AccountCommands}


async def test_setup_hands_the_cogs_the_cache_the_api_built(
    session: AsyncSession,
) -> None:
    # `setup` used to build this itself. `iCollectAPI` configures it at
    # construction now, so what matters here is that `setup` reads the
    # live one rather than building a second: a cog invalidating a cache
    # the checks do not read is the bug this pins.
    from .conftest import build_config, build_api_config, FakeBot

    bot = FakeBot(
        session,
        build_config(),
        build_api_config(cache={"enabled": True, "ttl_seconds": 99.0}),
    )

    await accounts.setup(bot)

    cache = status_cache()
    assert cache.enabled is True
    assert cache._ttl == 99.0
    assert all(cog._cache is cache for cog in bot.cogs_added)


# ── Public Surface ────────────────────────────────────────────────────────────

def test_the_package_exports_only_its_config_and_setup() -> None:
    # The lifecycle moved to `api.accounts`. What is left here is the
    # Discord half, and the root deliberately re-exports none of it: a
    # Discord-facing name on this root is charged to every importer of
    # the package, including the services of five other extensions.
    assert set(accounts.__all__) == {"AccountsCogConfig", "setup"}


@pytest.mark.parametrize(
    "name",
    [
        "AccountService",
        "AccountStatus",
        "StatusCache",
        "PurgeReport",
        "status_cache",
        "resolve_error_embed",
        "is_registered",
        "has_status",
        "resolve_status",
    ],
)
def test_the_package_root_does_not_re_export_the_moved_names(name: str) -> None:
    # A re-export left behind would give each of these two import paths,
    # and the cheap one would stop being the obvious one to reach for.
    assert not hasattr(accounts, name), name


def test_every_account_error_shares_a_base() -> None:
    # So a caller can catch the extension wholesale.
    for error in (
        RegistrationClosedError,
        DeletionClosedError,
        RestorationClosedError,
        NotRegisteredError,
        AlreadyRegisteredError,
        RestoreRequiredError,
        AccountBannedError,
    ):
        assert issubclass(error, AccountError), error.__name__
