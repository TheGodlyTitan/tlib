from __future__ import annotations
from typing import TYPE_CHECKING
from types import SimpleNamespace
import contextlib

import pytest
import pytest_asyncio
from discord import (
    utils as discord_utils,
    Locale,
)

from tests.fakes import (
    discord_sections,
    api_sections,
    FakeAPI,
)

from bot.cogs.accounts import AccountsCogConfig
from api.accounts import (
    StatusCacheConfig,
    AccountsAPIConfig,
    AccountService,
    configure_cache,
    StatusCache,
)

from tests.database.factories import build_player
from tests.database.helpers import persist

if TYPE_CHECKING:
    from typing import Any, AsyncGenerator
    from database.types import AsyncSession
    from database.models import Player


# The accounts suite runs its service against the real schema on in-memory
# SQLite — the `engine` and `session` fixtures come from the root conftest,
# shared with the repository and cache suites. A fake repository layer would
# only prove the service calls the methods the fake declares, and the two
# things most worth pinning here (lazy balance rows, a ban surviving a
# purge) are properties of the database rather than of the service.
#
# What *is* faked is Discord: the bot, the interaction and the user. Those
# have no behaviour this extension depends on beyond a handful of
# attributes, and constructing real ones needs a gateway connection.


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> AccountsCogConfig:
    """
    Build an `AccountsCogConfig` with every switch populated.

    Overrides are merged per-section, so a test names only the switch it
    turns off:

        build_config(deletion={"enabled": False})

    Parameters
    ----------
    **overrides
        Per-section dicts merged over the defaults.

    Returns
    -------
    `AccountsCogConfig`
        The validated config.
    """
    sections: dict[str, Any] = {
        "enabled": True,
        "registration": {
            "enabled": True,
        },
        "deletion": {
            "enabled": True,
        },
        "restoration": {
            "enabled": True,
        },
    }

    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(sections.get(key), dict):
            sections[key] = sections[key] | value
        else:
            sections[key] = value

    return AccountsCogConfig.model_validate(sections)


def build_api_config(**overrides) -> AccountsAPIConfig:
    """
    Build an `AccountsAPIConfig` with every section populated.

    The half that lives on `APIConfig`: what a registration grants,
    what a deletion does, the status cache every gated command reads,
    and the retention policy the sweep enforces. Overrides are merged
    per-section, the same way `build_config` merges the client's half.

    Parameters
    ----------
    **overrides
        Per-section dicts merged over the defaults.

    Returns
    -------
    `AccountsAPIConfig`
        The validated config.
    """
    sections: dict[str, Any] = {
        "cache": {
            "enabled":     False,  # opt in per test; see `cache`
            "ttl_seconds": 30.0,
            "max_entries": 100,
        },
        "auto_purge": {
            "enabled":        False,  # never start a real loop in a test
            "interval_hours": 24.0,
            "retention_days": 7,
            "batch_size":     None,
            "max_failures":   None,
            "dry_run":        False,
            "on_startup":     True,
        },
        "registration": {
            "starting_balances": {"coin": 100},
            "starting_items":    None,
        },
        "deletion": {
            "purge_mode": False,
        },
    }

    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(sections.get(key), dict):
            sections[key] = sections[key] | value
        else:
            sections[key] = value

    return AccountsAPIConfig.model_validate(sections)


@pytest.fixture
def config() -> AccountsCogConfig:
    """
    A fully-populated `AccountsCogConfig`, every switch on.

    Disabled by default so a test reads what the database holds rather than
    what a previous assertion happened to cache. The cache has its own
    suite, and the tests that want it enabled build their own config.
    """
    return build_config()


# ── Discord Doubles ───────────────────────────────────────────────────────────

class FakeAvatar:
    """Stands in for `discord.Asset` — embeds only read `.url`."""

    def __init__(self, url: str) -> None:
        self.url = url


class FakeUser:
    """
    Stands in for `discord.User`.

    Carries the three attributes the account embeds and service calls
    actually touch.
    """

    def __init__(self, id: int, name: str = "Tester") -> None:
        self.id   = id
        self.name = name
        self.display_avatar = FakeAvatar(f"https://cdn.test/{id}.png")


class FakeIcons:
    """
    Stands in for `IconRegistry`.

    Returns a recognisable placeholder for any icon asked for, so an embed
    renders without the registry having loaded anything.
    """

    def get_ui(self, name: str) -> str:
        return f":{name}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get(self, name: str) -> str:
        return f":{name}:"


class FakeFollowup:
    """
    Records what a command sent, in place of Discord's followup webhook.

    Attributes
    ----------
    sent : `list[dict]`
        One entry per `send`, holding the kwargs it was called with.
    """

    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send(self, **kwargs) -> None:
        self.sent.append(kwargs)

    @property
    def embed(self):
        """The embed of the single message sent, for the common assertion."""
        assert len(self.sent) == 1, f"expected one message, got {len(self.sent)}"
        return self.sent[0]["embed"]


class FakeResponse:
    """
    Records what was answered directly, in place of
    `InteractionResponse`.

    `/start` and `/restore` defer and reply through the followup. The
    deletion path answers its interaction directly instead — a modal
    on the button click, then either a refusal or an edit over the menu
    the button sat on — because neither a button nor a modal submit is
    deferred. `respond` chooses between the two sinks by asking
    `is_done`.

    Attributes
    ----------
    sent : `list[dict]`
        One entry per direct reply.
    edits : `list[dict]`
        One entry per in-place edit.
    modal
        The modal opened, if any.
    """

    def __init__(self) -> None:
        self.deferred = False
        self.ephemeral: bool | None = None
        self.sent:  list[dict] = []
        self.edits: list[dict] = []
        self.modal = None

    def is_done(self) -> bool:
        return self.deferred

    async def defer(self, *, ephemeral: bool = False) -> None:
        self.deferred  = True
        self.ephemeral = ephemeral

    async def send_message(self, **kwargs) -> None:
        self.sent.append(kwargs)

    async def edit_message(self, **kwargs) -> None:
        self.edits.append(kwargs)

    async def send_modal(self, modal) -> None:
        self.modal = modal


class FakeInteraction:
    """
    Stands in for `discord.Interaction`.

    Attributes
    ----------
    user : `FakeUser`
        Who invoked the command.
    client : `FakeBot`
        The bot, which the account checks reach through to resolve status.
    followup : `FakeFollowup`
        What the command sent back.
    response : `FakeResponse`
        Whether it deferred, and whatever was answered directly.
    created_at : `datetime`
        When the interaction was raised. `app_commands.checks.cooldown`
        reads this to place the invocation in its rate-limit window, which
        is the one piece of real `discord.Interaction` surface a check
        pipeline test needs beyond `user`/`client`.
    locale : `discord.Locale`
        The language the invoking client is set to. The real
        `discord.Interaction` always carries one, so the double holds
        one too even though nothing in this cog reads it.
    command : `None`
        Always None — no fake ever names a command. Read by
        `AccountCommands.cog_app_command_error`'s fallback logging, which
        already guards against exactly this with `interaction.command.name
        if interaction.command else "unknown"`.
    """

    def __init__(
        self,
        bot:    FakeBot,
        user:   FakeUser,
        locale: Locale = Locale.american_english,
    ) -> None:
        self.user       = user
        self.client     = bot
        self.followup   = FakeFollowup()
        self.response   = FakeResponse()
        self.created_at = discord_utils.utcnow()
        self.locale     = locale
        self.command    = None


class FakeBot:
    """
    Stands in for `BotClient`, over the test's own session.

    `get_service` mirrors the real one's construction —
    `cls(session, **kwargs)` inside an async context manager — but neither
    commits nor rolls back. The test session is never committed, so a
    rollback here would discard the rows the fixtures flushed rather than
    only the service's own writes. Transaction handling belongs to
    `BotClient.get_service` and is tested where it lives.

    Attributes
    ----------
    session : `AsyncSession`
        The session every service is built over.
    services : `list`
        Every service instance handed out, so a test can assert on what a
        cog constructed.
    """

    def __init__(
        self,
        session:    AsyncSession,
        config:     AccountsCogConfig,
        api_config: AccountsAPIConfig | None = None,
    ) -> None:
        self.session    = session
        self.icons      = FakeIcons()
        self.app_config = SimpleNamespace(
            api     = api_sections(
                accounts = api_config
                if api_config is not None
                else build_api_config(),
            ),
            discord = discord_sections(accounts=config),
        )

        # One `FakeAPI` in place of this suite's own service
        # binding: every provider on it is the real one.
        self.api = FakeAPI(
            session,
            config  = self.app_config,
        )
        self.services: list = []
        self.cogs_added: list = []
        self._ready = True

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        service = cls(self.session, **kwargs)
        self.services.append(service)
        yield service

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)

    async def wait_until_ready(self) -> None:
        return None


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def cache() -> StatusCache:
    """
    An enabled `StatusCache` with a long TTL, installed as the shared one.

    Installed rather than merely returned, because the `accounts`
    provider binds `status_cache()` and production has exactly one
    cache: `configure_cache` sets the module global and `setup` hands
    the same object to the cog. A fixture holding a second one would
    assert against a cache no service ever writes to. The root
    conftest's `_reset_status_cache` puts the original back.

    Long enough that nothing expires mid-test by accident — the tests
    that care about expiry set their own TTL.
    """
    return configure_cache(
        StatusCacheConfig(enabled=True, ttl_seconds=300.0, max_entries=100),
    )


@pytest.fixture
def bot(session: AsyncSession, config: AccountsCogConfig) -> FakeBot:
    """
    A `FakeBot` over the test session, carrying `config`.
    """
    return FakeBot(session, config)


@pytest.fixture
def user() -> FakeUser:
    """
    The invoking user, with a stable Discord ID.
    """
    return FakeUser(500_001)


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """
    An interaction from `user`, through `bot`.
    """
    return FakeInteraction(bot, user)


@pytest.fixture
def service(session: AsyncSession) -> AccountService:
    """
    An `AccountService` with no cache — every read hits the database.
    """
    return AccountService(session)


@pytest.fixture
def cached_service(session: AsyncSession, cache: StatusCache) -> AccountService:
    """
    An `AccountService` sharing the `cache` fixture, so a test can inspect
    what the service cached and invalidated.
    """
    return AccountService(session, cache=cache)


@pytest_asyncio.fixture
async def registered(
    service: AccountService,
    user:    FakeUser,
) -> int:
    """
    `user`, registered through the service. Returns their ID.
    """
    await service.register(user.id, {})
    return user.id


@pytest_asyncio.fixture
async def other_player(session: AsyncSession) -> Player:
    """
    A second persisted player, for scoping assertions.
    """
    row = build_player()
    await persist(session, row)
    return row


# ── Helpers ───────────────────────────────────────────────────────────────────

def check_predicate(decorator):
    """
    Extract the predicate from an `app_commands.check` decorator.

    The account checks are written as decorator factories, so the only way
    to exercise one directly is to apply it to something and read the
    predicate back off. discord.py stores them on the wrapped callable.

    Parameters
    ----------
    decorator
        The return value of `has_status(...)` or `is_registered()`.

    Returns
    -------
    The single async predicate the decorator carries.
    """
    async def command(interaction) -> None:
        ...

    wrapped = decorator(command)
    checks  = wrapped.__discord_app_commands_checks__
    assert len(checks) == 1, f"expected one check, got {len(checks)}"
    return checks[0]


async def invoke(command, cog, interaction) -> None:
    """
    Run an app command's body, bypassing its checks.

    The decorators are exercised on their own in `test_checks.py`; calling
    the callback directly keeps a command-body test about the body. It also
    sidesteps `@defer`, which would need a real interaction response.

    Parameters
    ----------
    command
        The `app_commands.Command` attribute on the cog.
    cog
        The cog instance, passed as `self`.
    interaction
        The interaction to run against.
    """
    await command.callback(cog, interaction)
