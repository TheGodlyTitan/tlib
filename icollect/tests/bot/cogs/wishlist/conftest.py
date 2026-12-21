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

from api.content import CatalogBuilder
from api.wishlist import WishlistService, WishlistAPIConfig
from bot.cogs.wishlist import WishlistCogConfig
from bot.cogs.wishlist.commands import WishlistCommands
from api.accounts import AccountService
from api.leveling import LevelingAPIConfig
from api.settings import SettingsAPIConfig
from database.repositories import WishlistRepository

from tests.database.helpers import persist
from lib.enums import (
    PrintFlags,
    Setting,
    Unlock,
)

from tests.database.factories import (
    build_expansion,
    build_series,
    build_rarity,
    build_print,
    build_card,
    build_set,
)

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Any,
    )
    from api.content import Catalog
    from database.types import AsyncSession


# The wishlist suite builds a real `Catalog` through `CatalogBuilder`
# rather than faking one. Every row the page renders is read off the
# cached graph — `print_.name`, `print_.card.rarity`,
# `print_.card.set.printed_total` — so a fake would pin the attribute
# names this extension happens to read instead of the rendering. The
# service's one interesting read, dropping a wish whose print the
# catalog cannot name, is also only real against a real store.
#
# Discord is faked, because it has no behaviour this extension depends
# on beyond a handful of attributes and needs a gateway to build.


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> WishlistAPIConfig:
    """
    Build a `WishlistAPIConfig`, overriding the fields a test names.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `WishlistAPIConfig`
        The validated config.
    """
    fields: dict[str, Any] = {"max_entries": 25}
    return WishlistAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def config() -> WishlistAPIConfig:
    """A config at the full twenty-five slots."""
    return build_config()


def build_leveling_config(**overrides) -> LevelingAPIConfig:
    """
    Build the unlock curve the gate reads off the bot.

    Every entry point into this extension runs `check_unlock`, which
    resolves the curve through `bot.app_config.api.leveling`, so
    the suite has to carry one. Wishlist sits at level 1 here, which
    every registered player is already on, so a test about the page is
    not also a test about the gate. `test_unlock_gate.py` raises it.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `LevelingAPIConfig`
        The validated config.
    """
    unlocks: dict[Unlock, int | None] = dict.fromkeys(Unlock)
    unlocks[Unlock.WISHLIST] = 1

    fields: dict[str, Any] = {"unlocks": unlocks}
    return LevelingAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def leveling() -> LevelingAPIConfig:
    """A curve granting the wishlist at level 1, so the gate is open."""
    return build_leveling_config()


# ── Catalog ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    Three cards under one set, covering what the wishlist branches on.

    `charizard` has three wishable prints plus one flagged
    `UNWISHABLE`, which is what makes "several prints of one card" and
    the flag filter testable at once. `pidgey` has a single print, so a
    reconcile of one card can be shown to leave another alone. `mewtwo`
    has nothing but an `UNWISHABLE` print, which is the card that
    should offer no control at all.

    Returns
    -------
    `dict`
        The persisted ORM rows, keyed for assertions to reach into.
    """
    series = build_series()
    await persist(session, series)

    expansion = build_expansion(series.id)
    await persist(session, expansion)

    set_ = build_set(expansion.id)
    await persist(session, set_)

    # The strict integrity check refuses a set holding cards at a
    # rarity it does not configure, so the set declares the one
    # `build_card` defaults to.
    await persist(session, build_rarity(set_.id))

    charizard = build_card(set_.id, name="Charizard", number="4")
    pidgey    = build_card(set_.id, name="Pidgey", number="60")
    mewtwo    = build_card(set_.id, name="Mewtwo", number="10")
    await persist(session, charizard, pidgey, mewtwo)

    plain = build_print(charizard.id)
    holo  = build_print(charizard.id, variant="Holofoil")
    first = build_print(charizard.id, variant="1st Edition")
    error = build_print(
        charizard.id,
        variant = "Misprint",
        flags   = PrintFlags.UNWISHABLE,
    )
    pidgey_print = build_print(pidgey.id)
    mewtwo_print = build_print(mewtwo.id, flags=PrintFlags.UNWISHABLE)
    await persist(
        session, plain, holo, first, error, pidgey_print, mewtwo_print,
    )

    return {
        "charizard":        charizard,
        "pidgey":           pidgey,
        "mewtwo":           mewtwo,
        "charizard_prints": (plain, holo, first),
        "unwishable":       error,
        "pidgey_print":     pidgey_print,
        "mewtwo_print":     mewtwo_print,
    }


@pytest_asyncio.fixture
async def store(catalog, session: AsyncSession) -> Catalog:
    """
    A real `Catalog` built over the `catalog` fixture.
    """
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = True,
        strict          = True,
    )
    return await builder.build()


# ── Discord Doubles ───────────────────────────────────────────────────────────

class FakeAvatar:
    """Stands in for `discord.Asset` - embeds only read `.url`."""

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

    def get_rarity(self, rarity) -> str:
        return f":{rarity.value}:"

    def get_card(self, supertype, energy, subtypes) -> str:
        return f":{supertype.name.lower()}:"


class FakeTree:
    """
    Stands in for `CommandTree`, recording what `setup` registered.

    Attributes
    ----------
    commands : `list`
        Every command added, which for this extension is its context
        menu.
    """

    def __init__(self) -> None:
        self.commands: list = []

    def add_command(self, command, **kwargs) -> None:
        self.commands.append(command)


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
        self.modal     = None
        self.edited:   dict | None = None

    def is_done(self) -> bool:
        return self.deferred

    async def send_modal(self, modal) -> None:
        self.modal = modal

    async def edit_message(self, **kwargs) -> None:
        self.edited = kwargs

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
    response : `FakeResponse`
        Whether it deferred, and the direct-reply sink.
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
        self.response = FakeResponse(self.sent)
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


class FakeBot:
    """
    Stands in for `BotClient`, over the test's own session.

    `get_service` mirrors the real one's construction without
    committing: the test session is never committed, so a rollback here
    would discard the rows the fixtures flushed rather than only a
    service's own writes.

    Attributes
    ----------
    catalog : `Catalog`
        The real built catalog the wishes resolve against.
    app_config : `SimpleNamespace`
        Carries this extension's config and the leveling one, which
        unlock gate reads.
    tree : `FakeTree`
        What `setup` registered.
    cogs_added : `list`
        Every cog `setup` added.
    cogs : `dict`
        What `get_cog` resolves, by name. Empty by default, which is
        the state of a bot running without the catalog loaded.
    """

    def __init__(
        self,
        session:  AsyncSession,
        config:   WishlistAPIConfig,
        catalog:  Catalog,
        leveling: LevelingAPIConfig,
        switch:   WishlistCogConfig | None = None,
    ) -> None:
        self.session    = session
        self.icons      = FakeIcons()
        self.catalog    = catalog
        self.tree       = FakeTree()
        self.app_config = SimpleNamespace(
            api     = api_sections(
                wishlist = config,
                leveling = leveling,
                settings = SettingsAPIConfig.model_validate({
                    "visible": [Setting.PUBLIC_WISHLIST.value],
                }),
            ),
            discord = discord_sections(
                wishlist = switch if switch is not None else WishlistCogConfig(
                    enabled = True,
                ),
            ),
        )

        # One `FakeAPI` in place of this suite's own service
        # binding: every provider on it is the real one.
        self.api = FakeAPI(
            session,
            config  = self.app_config,
            catalog = self.catalog,
        )
        self.cogs_added: list = []
        self.cogs: dict  = {}

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        async with self.api.get_service(cls, **kwargs) as service:
            yield service

    def get_cog(self, name: str):
        """The cog registered under a name, or None for an absent one."""
        return self.cogs.get(name)

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def bot(
    session:  AsyncSession,
    config:   WishlistAPIConfig,
    store:    Catalog,
    leveling: LevelingAPIConfig,
) -> FakeBot:
    """A `FakeBot` over the test session and the built catalog."""
    return FakeBot(session, config, store, leveling)


@pytest.fixture
def user() -> FakeUser:
    """The invoking user, with a stable Discord ID."""
    return FakeUser(800_001)


@pytest.fixture
def other() -> FakeUser:
    """A second user, for the other-view and unavailable cases."""
    return FakeUser(800_002, name="Other")


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """A deferred interaction from `user`, as `@defer` would leave it."""
    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True
    return interaction


@pytest.fixture
def cog(bot: FakeBot) -> WishlistCommands:
    """The cog under test."""
    return WishlistCommands(bot, bot.app_config.discord.wishlist)


@pytest.fixture
def service(
    session: AsyncSession,
    store:   Catalog,
    config:  WishlistAPIConfig,
) -> WishlistService:
    """A `WishlistService` over the test session and built catalog."""
    return WishlistService(
        session,
        catalog     = store,
        max_entries = config.max_entries,
    )


@pytest.fixture
def wishes(session: AsyncSession) -> WishlistRepository:
    """
    A `WishlistRepository`, for seeding rows the service then reads.

    The service has no write half yet, so a test that needs an existing
    wish puts it there through the repository.
    """
    return WishlistRepository(session)


@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """
    An uncached `AccountService`, for registering and banning a player.

    Uncached on purpose: the suite asserts on what the database holds,
    not on what a previous assertion cached.
    """
    return AccountService(session)


@pytest_asyncio.fixture
async def registered(accounts: AccountService, user: FakeUser) -> int:
    """`user`, registered through the account service. Returns their ID."""
    await accounts.register(user.id, {})
    return user.id
