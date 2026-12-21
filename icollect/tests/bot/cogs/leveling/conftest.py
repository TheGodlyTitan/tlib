from __future__ import annotations
from typing import TYPE_CHECKING
from types import SimpleNamespace
import contextlib

import pytest
import pytest_asyncio

from tests.fakes import (
    discord_sections,
    api_sections,
    FakeAPI,
)

from bot.cogs.leveling import LevelingCogConfig
from bot.cogs.leveling.commands import LevelingCommands
from api.leveling import LevelingAPIConfig, LevelingService
from api.accounts import AccountService
from lib.enums import Unlock

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Any,
    )
    from database.types import AsyncSession


# The leveling suite runs its service against the real schema on in-memory
# SQLite, through the `engine` and `session` fixtures in the root
# conftest. What the service does is grant rows and read them back, and
# the invariant most worth having — an unlock surviving a level raised
# above the player who holds it — is a property of the rows, which a
# faked repository would assert nothing about.
#
# Discord is faked, as it is in every extension suite: it has no
# behaviour this extension depends on beyond a handful of attributes,
# and needs a gateway to build.


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> LevelingAPIConfig:
    """
    Build a `LevelingAPIConfig`, overriding the fields a test names.

    The default curve is derived from the enum's own order rather than
    restating the shipped table, which is the same mapping and cannot
    drift from it when a member is added. A test that cares about a
    particular level passes its own `unlocks`.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `LevelingAPIConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "unlocks": {
            unlock.value: level
            for level, unlock in enumerate(Unlock, start=1)
        },
    }
    return LevelingAPIConfig.model_validate(fields | overrides)


def build_cog_config(**overrides) -> LevelingCogConfig:
    """
    Build a `LevelingCogConfig`, overriding the fields a test names.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `LevelingCogConfig`
        The validated config.
    """
    fields: dict[str, Any] = {"enabled": True, "bar_width": 20}
    return LevelingCogConfig.model_validate(fields | overrides)


def full_curve(level: int) -> dict[str, int]:
    """
    Every unlock at one level, for a test that wants them all granted
    or all withheld at once.

    Parameters
    ----------
    level : `int`
        The level to put every unlock at.

    Returns
    -------
    `dict[str, int]`
        A complete mapping, which is what the config validator wants.
    """
    return {unlock.value: level for unlock in Unlock}


@pytest.fixture
def config() -> LevelingAPIConfig:
    """An enabled config on the shipped curve's shape."""
    return build_config()


# ── Discord Doubles ───────────────────────────────────────────────────────────

class FakeAvatar:
    """Stands in for `discord.Asset` — embeds only read `.url`."""

    def __init__(self, url: str) -> None:
        self.url = url


class FakeUser:
    """Stands in for `discord.User`."""

    def __init__(self, id: int, name: str = "Tester") -> None:
        self.id   = id
        self.name = name
        self.display_avatar = FakeAvatar(f"https://cdn.test/{id}.png")


class FakeIcons:
    """
    Stands in for `IconRegistry`.

    Returns a recognisable placeholder for anything asked for, so an
    embed renders without the registry having loaded.
    """

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get(self, key: str) -> str:
        return f":{key}:"


class FakeResponse:
    """
    Records a direct reply, in place of `InteractionResponse`.

    `respond` chooses between this and the followup by asking
    `is_done()`, so both sinks write into the interaction's one `sent`
    list and a test never has to know which was used.
    """

    def __init__(self, sent: list) -> None:
        self._sent     = sent
        self.deferred  = False
        self.ephemeral: bool | None = None

    def is_done(self) -> bool:
        return self.deferred

    async def defer(self, *, ephemeral: bool = False) -> None:
        self.deferred  = True
        self.ephemeral = ephemeral

    async def send_message(self, **kwargs) -> None:
        self._sent.append(kwargs)


class FakeFollowup:
    """Records a deferred reply, in place of Discord's followup webhook."""

    def __init__(self, sent: list) -> None:
        self._sent = sent

    async def send(self, **kwargs) -> None:
        self._sent.append(kwargs)


class FakeInteraction:
    """
    Stands in for `discord.Interaction`.

    Attributes
    ----------
    user : `FakeUser`
        Who invoked.
    client : `FakeBot`
        The bot, which the checks and the cog reach through.
    sent : `list[dict]`
        One entry per reply, whichever sink sent it.
    response : `FakeResponse`
        Whether it deferred, and the direct-reply sink.
    followup : `FakeFollowup`
        The deferred-reply sink.
    command : `None`
        Always None. Read only by the error handler's fallback logging,
        which already guards for it.
    """

    def __init__(self, bot: FakeBot, user: FakeUser) -> None:
        self.user     = user
        self.client   = bot
        self.sent:     list[dict] = []
        self.response = FakeResponse(self.sent)
        self.followup = FakeFollowup(self.sent)
        self.command  = None

    @property
    def embed(self):
        """The embed of the single reply sent, for the common assertion."""
        assert len(self.sent) == 1, f"expected one reply, got {len(self.sent)}"
        return self.sent[0]["embed"]


class FakeBot:
    """
    Stands in for `BotClient`, over the test's own session.

    `get_service` mirrors the real one's construction without
    committing: the test session is never committed, so a rollback here
    would discard the rows the fixtures flushed rather than only a
    service's own writes.
    """

    def __init__(
        self,
        session: AsyncSession,
        config:  LevelingAPIConfig,
        switch:  LevelingCogConfig | None = None,
    ) -> None:
        self.session    = session
        self.icons      = FakeIcons()
        self.app_config = SimpleNamespace(
            api     = api_sections(leveling=config),
            discord = discord_sections(
                leveling = switch if switch is not None else build_cog_config(),
            ),
        )

        # One `FakeAPI` in place of this suite's own service
        # binding: every provider on it is the real one.
        self.api = FakeAPI(
            session,
            config  = self.app_config,
        )
        self.cogs_added: list = []

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        async with self.api.get_service(cls, **kwargs) as service:
            yield service

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def bot(session: AsyncSession, config: LevelingAPIConfig) -> FakeBot:
    """A `FakeBot` over the test session."""
    return FakeBot(session, config)


@pytest.fixture
def user() -> FakeUser:
    """The invoking user, with a stable Discord ID."""
    return FakeUser(700_001)


@pytest.fixture
def other() -> FakeUser:
    """A second user, for the somebody-else's-profile case."""
    return FakeUser(700_002, name="Other")


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """A deferred interaction from `user`, as `@defer` would leave it."""
    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True
    return interaction


@pytest.fixture
def cog(bot: FakeBot) -> LevelingCommands:
    """The cog under test."""
    return LevelingCommands(bot, bot.app_config.discord.leveling)


@pytest.fixture
def service(
    session: AsyncSession,
    config:  LevelingAPIConfig,
) -> LevelingService:
    """A `LevelingService` over the test session."""
    return LevelingService(session, unlocks=config.unlocks)


@pytest.fixture
def make_service(session: AsyncSession):
    """
    Build a `LevelingService` on a curve of the test's choosing.

    Retuning the curve between two services over one session is how
    the permanence tests work: grant on one curve, read on another,
    and assert the rows did not move.
    """
    def make(**overrides) -> LevelingService:
        curve = build_config(**overrides).unlocks
        return LevelingService(session, unlocks=curve)
    return make


@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """
    An uncached `AccountService`, for registering a player.

    Uncached on purpose: the suite asserts on what the database holds,
    not on what a previous assertion cached.
    """
    return AccountService(session)


@pytest_asyncio.fixture
async def registered(accounts: AccountService, user: FakeUser) -> int:
    """`user`, registered through the account service. Returns their ID."""
    await accounts.register(user.id, {})
    return user.id
