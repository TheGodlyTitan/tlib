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

from api.settings import SettingsService
from api.settings import SettingsAPIConfig
from bot.cogs.settings import SettingsCogConfig
from bot.cogs.settings.commands import SettingsCommands
from api.accounts import AccountService
from lib.enums import (
    SettingGroup,
    Setting,
)

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Any,
    )
    from database.types import AsyncSession


# The settings suite runs against the real schema on in-memory SQLite,
# through the `engine` and `session` fixtures in the root conftest. What
# this extension does is write rows and read them back against the
# defaults in `SETTINGS`, and the invariant most worth having — a
# setting left alone reading its default while a changed one reads its
# row — is a property of the rows, which a faked repository would
# assert nothing about.
#
# Discord is faked, as it is in every extension suite: it has no
# behaviour this extension depends on beyond a handful of attributes,
# and needs a gateway to build.


# The settings the suite names, chosen for their shape rather than their
# subject. Named rather than indexed off the enum, because which
# settings the shipped config shows is config's business and a test
# should not change meaning when an operator edits it.
#
# `MODE` and `ANNOUNCE` share the general page, which is the shipped
# file's shape: one page mixing a setting that opens a modal with one
# that writes on the spot. `FIRST` and `SECOND` are two toggles on one
# page, which the general page cannot supply — it holds exactly one.

# The one setting that is not a toggle. Picking it opens the modal.
MODE = Setting.PLAY_MODE

# The other setting that is not a toggle, and the reason the modal is
# not a Play Mode modal: both open it, and a value accepted by one must
# not be accepted for the other.
ZONE = Setting.ACCOUNT_TIMEZONE

# A general toggle, on by default, beside `MODE` on the home page.
ANNOUNCE = Setting.GAME_ANNOUNCEMENTS

# Two draw toggles, both on by default, so a test can change one and
# assert the other did not move.
FIRST  = Setting.DRAW_IMAGES
SECOND = Setting.DRAW_BROADCAST

# A setting the test config deliberately lists nowhere, for the
# authorisation case.
HIDDEN = Setting.PUBLIC_BINDER


# ── Config ────────────────────────────────────────────────────────────────────

# The config is one flat list, and a test says which settings it wants
# by page because that is how it reads: a page is the settings whose
# `SettingSpec.group` names it. `build_config` flattens these in
# `SettingGroup` order, which is the order the shipped file is written
# in.
DEFAULT_PAGES: dict[str, list[str]] = {
    "general":  [MODE.value, ANNOUNCE.value],
    "draw":     [],
    "leveling": [],
    "profile":  [],
    "payments": [],
}


def build_config(**pages) -> SettingsAPIConfig:
    """
    Build a `SettingsAPIConfig`, overriding the pages a test names.

    Defaults to the general page alone, which is the shipped file's
    shape rather than its contents: one page populated and the rest
    empty, so the menu carries no navigation select. A test that cares
    about a second page passes it.

    Parameters
    ----------
    **pages
        Page lists merged over the defaults, keyed by page name. A
        list may hold any setting; nothing checks it against the page
        it was passed under.

    Returns
    -------
    `SettingsAPIConfig`
        The validated config.
    """
    merged  = DEFAULT_PAGES | pages
    visible = [
        setting
        for group in SettingGroup
        for setting in merged.get(group.value, ())
    ]
    return SettingsAPIConfig.model_validate({"visible": visible})


def build_switch(*, enabled: bool = True) -> SettingsCogConfig:
    """
    Build a `SettingsCogConfig` — the client's half, the switch alone.

    Parameters
    ----------
    enabled : `bool`
        The master switch.

    Returns
    -------
    `SettingsCogConfig`
        The validated config.
    """
    return SettingsCogConfig(enabled=enabled)


@pytest.fixture
def config() -> SettingsAPIConfig:
    """A config showing the general page alone."""
    return build_config()


@pytest.fixture
def both_pages() -> SettingsAPIConfig:
    """A config with the general page and the draw page populated."""
    return build_config(draw=[FIRST.value, SECOND.value])


# The general page with both choice settings on it. Its own fixture
# rather than an addition to `DEFAULT_PAGES`, so the cases that assert
# what the home page lists keep asserting two entries.
ZONE_GENERAL = [MODE.value, ANNOUNCE.value, ZONE.value]


@pytest.fixture
def zone_page() -> SettingsAPIConfig:
    """A config whose general page also offers the timezone setting."""
    return build_config(general=ZONE_GENERAL)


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
    embed renders without the registry having loaded. The toggle icons
    come back as `:toggle_on:` / `:toggle_off:`, which is what the
    rendering tests read state off.
    """

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get(self, key: str) -> str:
        return f":{key}:"


class FakeResponse:
    """
    Records a direct reply or an in-place edit.

    `respond` chooses between this and the followup by asking
    `is_done()`, and the view answers through
    `Interaction.edit_original_response`. Every sink writes into the
    interaction's one `sent` list, so a test never has to know which
    was used.

    A modal is the exception and lands in `modals` instead. It is not
    a reply the player reads — it is a control they have yet to
    submit, and the write that follows arrives as its own interaction.
    """

    def __init__(self, sent: list, modals: list) -> None:
        self._sent     = sent
        self._modals   = modals
        self.deferred  = False
        self.ephemeral: bool | None = None

    def is_done(self) -> bool:
        return self.deferred

    async def defer(self, *, ephemeral: bool = False) -> None:
        self.deferred  = True
        self.ephemeral = ephemeral

    async def send_message(self, **kwargs) -> None:
        self._sent.append(kwargs)

    async def edit_message(self, **kwargs) -> None:
        self._sent.append(kwargs)

    async def send_modal(self, modal) -> None:
        self._modals.append(modal)


class FakeFollowup:
    """Records a deferred reply, in place of Discord's followup webhook."""

    def __init__(self, sent: list) -> None:
        self._sent = sent

    async def send(self, **kwargs) -> None:
        self._sent.append(kwargs)


class FakeMessage:
    """
    What `edit_original_response` hands back, for a view to keep.

    `BaseView.on_timeout` edits it to put the disabled controls on
    screen, so the view needs something with an `edit`.
    """

    def __init__(self) -> None:
        self.edits: list[dict] = []

    async def edit(self, **kwargs) -> None:
        self.edits.append(kwargs)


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
    modals : `list`
        One entry per modal sent, in the order they were sent.
    response : `FakeResponse`
        Whether it deferred, the direct-reply sink, the edit sink, and
        the modal sink.
    followup : `FakeFollowup`
        The deferred-reply sink.
    message : `FakeMessage`
        What every `edit_original_response` returns, and so what a
        view keeps for its timeout.
    command : `None`
        Always None. Read only by the error handler's fallback logging,
        which already guards for it.
    """

    def __init__(self, bot: FakeBot, user: FakeUser) -> None:
        self.user     = user
        self.client   = bot
        self.sent:     list[dict] = []
        self.modals:   list = []
        self.response = FakeResponse(self.sent, self.modals)
        self.followup = FakeFollowup(self.sent)
        self.message  = FakeMessage()
        self.command  = None

    async def edit_original_response(self, **kwargs) -> FakeMessage:
        self.sent.append(kwargs)
        return self.message

    @property
    def embed(self):
        """The embed of the single reply sent, for the common assertion."""
        assert len(self.sent) == 1, f"expected one reply, got {len(self.sent)}"
        return self.sent[0]["embed"]

    @property
    def latest(self) -> dict:
        """The most recent reply, for a view that has redrawn."""
        assert self.sent, "nothing was sent"
        return self.sent[-1]

    @property
    def modal(self):
        """The single modal sent, for the common assertion."""
        assert len(self.modals) == 1, (
            f"expected one modal, got {len(self.modals)}"
        )
        return self.modals[0]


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
        config:  SettingsAPIConfig,
        switch:  SettingsCogConfig | None = None,
    ) -> None:
        self.session    = session
        self.icons      = FakeIcons()
        self.app_config = SimpleNamespace(
            api     = api_sections(settings=config),
            discord = discord_sections(
                settings = switch if switch is not None else build_switch(),
            ),
        )

        # One `FakeAPI` in place of this suite's own service
        # binding: every provider on it is the real one.
        self.api = FakeAPI(
            session,
            config  = self.app_config,
        )
        self.cogs_added: list = []
        self.cogs: dict[str, Any] = {}

    def get_cog(self, name: str):
        """The registry `ProfileView` resolves a section through."""
        return self.cogs.get(name)

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        async with self.api.get_service(cls, **kwargs) as service:
            yield service

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def bot(session: AsyncSession, config: SettingsAPIConfig) -> FakeBot:
    """A `FakeBot` over the test session."""
    return FakeBot(session, config)


@pytest.fixture
def user() -> FakeUser:
    """The invoking user, with a stable Discord ID."""
    return FakeUser(800_001)


@pytest.fixture
def other() -> FakeUser:
    """A second user, for the somebody-else's-profile case."""
    return FakeUser(800_002, name="Other")


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """A deferred interaction from `user`, as `@defer` would leave it."""
    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True
    return interaction


@pytest.fixture
def cog(bot: FakeBot, config: SettingsAPIConfig) -> SettingsCommands:
    """The cog under test."""
    return SettingsCommands(
        bot, bot.app_config.discord.settings, config,
    )


@pytest.fixture
def service(
    session: AsyncSession,
    config:  SettingsAPIConfig,
) -> SettingsService:
    """A `SettingsService` over the test session."""
    return SettingsService(session, visible=config.visible)


@pytest.fixture
def make_service(session: AsyncSession):
    """
    Build a `SettingsService` on a config of the test's choosing.

    What authorises a write is which settings the config shows, so a
    test of that rule needs a service built on its own config rather
    than the fixture's.
    """
    def make(**overrides) -> SettingsService:
        visible = build_config(**overrides).visible
        return SettingsService(session, visible=visible)
    return make


@pytest.fixture
def service_factory(service: SettingsService):
    """
    The factory a `SettingsView` holds, over the one test session.

    The real one opens a session per change. Here every change shares
    the test's session, so a write is visible to the next read without
    a commit the suite never makes.
    """
    @contextlib.asynccontextmanager
    async def factory() -> AsyncGenerator[SettingsService, None]:
        yield service
    return factory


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
