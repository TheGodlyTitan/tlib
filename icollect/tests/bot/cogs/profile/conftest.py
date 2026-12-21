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

from api.content.live import publish_catalog
from api.profiles import ProfileService
from bot.cogs.profile import ProfileCogConfig
from api.leveling import LevelingAPIConfig
from api.achievements import AchievementsAPIConfig
from bot.cogs.achievements import AchievementsCogConfig
from lib.enums import Unlock
from bot.cogs.profile.commands import ProfileCommands
from api.accounts import AccountService

from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_series,
    build_player,
    build_print,
    build_card,
    build_copy,
    build_set,
)

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Awaitable,
        Callable,
        Any,
    )
    from lib.enums import Currency
    from database.types import AsyncSession
    from database.models import CardCopy


# The profile suite runs its service against the real schema on in-memory
# SQLite, through the `engine` and `session` fixtures in the root
# conftest. Every figure a profile shows is a query over rows in five
# tables, so a faked repository layer would pin the call list rather than
# the arithmetic, and the two cases most worth having (a player with no
# rows anywhere, and three copies of two cards counting as two) are
# properties of the database.
#
# Two things are faked. Discord, which has no behaviour this extension
# depends on beyond a handful of attributes and needs a gateway to build.
# And the catalog, because the only thing read from it is
# `len(card_list)`: building a real `Catalog` would run the content
# pipeline for one integer, and what a built store contains is pinned in
# `tests/api/content/catalog`.


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> ProfileCogConfig:
    """
    Build a `ProfileCogConfig`, overriding the fields a test names.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `ProfileCogConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "enabled":    True,
        "currencies": ["coin", "gold"],
        "sections":   [],
    }
    return ProfileCogConfig.model_validate(fields | overrides)


def build_achievements_config(*ids: str) -> AchievementsAPIConfig:
    """
    An achievements section defining one entry per id.

    The profile reads a count off these, never a name, so every
    definition is the same count ladder under a different id. The
    switch that lets the count be read at all is
    `AchievementsCogConfig`, which `FakeBot` turns on whenever it is
    handed one of these.

    Parameters
    ----------
    *ids : `str`
        The definition ids, which decide the total.

    Returns
    -------
    `AchievementsAPIConfig`
        The validated section.
    """
    return AchievementsAPIConfig.model_validate({
        "definitions": [
            {
                "id":          achievement_id,
                "name":        achievement_id,
                "description": f"Do the {achievement_id} thing",
                "group":       "draw",
                "difficulty":  "easy",
                "trigger": {
                    "method":     "count_stat",
                    "stat":       "draws_total",
                    "comparison": "gte",
                    "target":     100,
                },
            }
            for achievement_id in ids
        ],
    })


def build_leveling_config() -> LevelingAPIConfig:
    """
    A levels config, which the achievements provider reads a curve off.

    The profile asserts no XP and no unlock. It reads the achievement
    count, and the provider behind that read grants a reward's XP
    through `LevelingService`, so it wants a curve whether or not one
    is ever paid. The same reason the draw and wishlist suites carry
    one.

    The curve is derived from the enum's own order rather than
    restating the shipped table, since every member needs a level and
    none of them is asserted here.
    """
    return LevelingAPIConfig(
        unlocks = {
            unlock: level
            for level, unlock in enumerate(Unlock, start=1)
        },
    )


@pytest.fixture
def config() -> ProfileCogConfig:
    """An enabled config showing coin and gold, with no navigation."""
    return build_config()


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

    def get_currency(self, currency: Currency) -> str:
        return f":{currency.value}:"


class FakeCatalog:
    """
    Stands in for `Catalog`, holding only what a profile reads.

    `card_list` is the catalog size the completion figure divides by.
    """

    def __init__(self, cards: int = 0) -> None:
        self.card_list = tuple(range(cards))


# A faked catalog behind the real `publish_catalog`: the cog opens
# `bot.api.content()` and reads `card_list` off whatever is published,
# which is the whole of what it uses the catalog for.
def _publish(cards: int) -> None:
    """Publish a catalog of this many cards, as a rebuild does."""
    publish_catalog(FakeCatalog(cards))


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

    An edit lands in `edited` rather than in `sent`, because
    `open_profile` replaces the message it was called from instead of
    answering with a new one.
    """

    def __init__(self, sent: list) -> None:
        self._sent     = sent
        self.deferred  = False
        self.ephemeral: bool | None = None
        self.edited:   dict | None  = None

    def is_done(self) -> bool:
        return self.deferred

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

    Attributes
    ----------
    tree : `FakeTree`
        What `setup` registered.
    cogs_added : `list`
        Every cog `setup` added.
    cogs : `dict[str, object]`
        Cogs `get_cog` can resolve, which is how `ProfileView` reaches
        a section. Empty by default, so a profile renders with no
        navigation unless a test puts a section there.

    Parameters
    ----------
    config : `ProfileCogConfig`
        The client's section, reached as `app_config.discord.profile`
        and handed to the cog as well. Its `sections` decide the
        profile's navigation.
    cards : `int`
        How many cards the catalog this publishes holds, which is the
        total the completion figure is measured against.
    achievements : `AchievementsAPIConfig` | `None`
        The achievements definitions, which the profile reads a count
        out of. None is no feature, and no count on the profile: the
        client's switch is set from whether this is given.
    """

    def __init__(
        self,
        session:      AsyncSession,
        config:       ProfileCogConfig,
        cards:        int = 0,
        achievements: AchievementsAPIConfig | None = None,
    ) -> None:
        _publish(cards)

        self.session    = session
        self.icons      = FakeIcons()
        self.tree       = FakeTree()
        self.app_config = SimpleNamespace(
            api     = api_sections(
                leveling     = build_leveling_config(),
                achievements = achievements,
            ),
            discord = discord_sections(
                profile      = config,
                achievements = (
                    None if achievements is None
                    else AchievementsCogConfig(enabled=True)
                ),
            ),
        )

        # One `FakeAPI` in place of this suite's own service
        # binding: every provider on it is the real one.
        self.api = FakeAPI(
            session,
            config  = self.app_config,
        )
        self.cogs_added: list = []
        self.cogs: dict[str, object] = {}

    def get_cog(self, name: str):
        return self.cogs.get(name)

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        async with self.api.get_service(cls, **kwargs) as service:
            yield service

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def bot(session: AsyncSession, config: ProfileCogConfig) -> FakeBot:
    """A `FakeBot` over the test session, with an empty catalog."""
    return FakeBot(session, config)


@pytest.fixture
def user() -> FakeUser:
    """The invoking user, with a stable Discord ID."""
    return FakeUser(700_001)


@pytest.fixture
def other() -> FakeUser:
    """A second user, for the other-view and unavailable cases."""
    return FakeUser(700_002, name="Other")


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """A deferred interaction from `user`, as `@defer` would leave it."""
    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True
    return interaction


@pytest.fixture
def cog(bot: FakeBot, config: ProfileCogConfig) -> ProfileCommands:
    """The cog under test."""
    return ProfileCommands(bot, config)


@pytest.fixture
def service(session: AsyncSession) -> ProfileService:
    """A `ProfileService` over the test session."""
    return ProfileService(session)


@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """
    An uncached `AccountService`, for registering and banning a player.

    Uncached on purpose: the profile suite asserts on what the database
    holds, not on what a previous assertion cached.
    """
    return AccountService(session)


@pytest_asyncio.fixture
async def registered(accounts: AccountService, user: FakeUser) -> int:
    """`user`, registered through the account service. Returns their ID."""
    await accounts.register(user.id, {})
    return user.id


@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    Two cards with one print each, under one series.

    The smallest chain a copy can hang off, since `copies` holds a
    RESTRICT against both `cards` and `prints`.
    """
    series = build_series()
    await persist(session, series)

    expansion = build_expansion(series.id)
    await persist(session, expansion)

    set_ = build_set(expansion.id)
    await persist(session, set_)

    first  = build_card(set_.id)
    second = build_card(set_.id)
    await persist(session, first, second)

    first_print  = build_print(first.id)
    second_print = build_print(second.id)
    await persist(session, first_print, second_print)

    return {
        "cards":  (first, second),
        "prints": (first_print, second_print),
    }


@pytest.fixture
def make_copy(
    session: AsyncSession,
    catalog: dict,
) -> Callable[..., Awaitable[CardCopy]]:
    """
    Build and persist a copy of one of the catalog's cards.

    `index` picks which of the two cards the copy is of, so a test
    states "another copy of the same card" by repeating the index.
    """
    async def make(player_id: int, index: int = 0, **overrides) -> CardCopy:
        card  = catalog["cards"][index]
        print_ = catalog["prints"][index]

        row = build_copy(print_.id, card.id, player_id, **overrides)
        await persist(session, row)
        return row

    return make
