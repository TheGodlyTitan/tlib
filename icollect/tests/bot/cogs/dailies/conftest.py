from __future__ import annotations
from typing import TYPE_CHECKING
from types import SimpleNamespace
from random import Random
import contextlib

import pytest
import pytest_asyncio

from tests.fakes import (
    discord_sections,
    api_sections,
    FakeAPI,
)

from api.content import CatalogBuilder
from pools import PrintPool
from api.accounts import AccountService
from api.leveling import LevelingAPIConfig
from api.dailies import DailiesAPIConfig
from bot.cogs.dailies import DailiesCogConfig
from bot.cogs.dailies.commands import DailyCommands
from database.repositories import DailyRepository
from lib.enums import (
    Currency,
    Unlock,
)

from tests.database.helpers import persist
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
    from database.models import PrintRow
    from database.types import AsyncSession


# This suite builds a real `Catalog` over real schema and reaches
# the real `DailyService` through `FakeAPI`, so a test of the command
# covers its provider as well. Discord is faked, because it has no
# behaviour this extension depends on beyond a handful of attributes
# and needs a gateway to build.
#
# The clock is not frozen, and nothing here needs it to be: no case
# seeds a claim on a neighbouring day. The calendar grid is
# `test_board_embed.py`'s subject, built from `DailyBoard` values
# directly, where a month is a parameter rather than whatever today
# happens to fall in.


POOL_ID = "dailypool"

BASE_XP   = 30
BASE_COIN = 100

MILESTONE_AT = 2


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> DailiesAPIConfig:
    """
    Build a `DailiesAPIConfig`, overriding the sections a test names.

    Fixed figures and one small milestone. This suite is about what the
    screen draws rather than what a claim pays, so the only reason the
    numbers are here at all is that the reveal renders them.

    Parameters
    ----------
    **overrides
        Section values merged over the defaults.

    Returns
    -------
    `DailiesAPIConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "reward": {
            "xp":       BASE_XP,
            "currency": {Currency.COIN: BASE_COIN},
        },
        "milestones": {
            MILESTONE_AT: {"currency": {Currency.COIN: 500}},
        },
    }
    return DailiesAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def config() -> DailiesAPIConfig:
    """A fixed base reward and one milestone at two claims."""
    return build_config()


def build_leveling_config(**overrides) -> LevelingAPIConfig:
    """
    Build the unlock curve the dailies provider reads off the bot.

    Dailies sits behind no unlock of its own, and the curve is here
    only because `DailyService` grants XP through `LevelingService`,
    which the provider binds it for.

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

    fields: dict[str, Any] = {"unlocks": unlocks}
    return LevelingAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def leveling() -> LevelingAPIConfig:
    """A curve granting nothing, since dailies is behind no unlock."""
    return build_leveling_config()


# ── Catalog ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def card_print(session: AsyncSession) -> PrintRow:
    """One print under one set, which is every card a daily can pay."""
    series = build_series()
    await persist(session, series)

    expansion = build_expansion(series.id)
    await persist(session, expansion)

    set_ = build_set(expansion.id)
    await persist(session, set_)

    # The strict integrity check refuses a set holding cards at a
    # rarity it does not configure.
    card = build_card(set_.id, name="Pidgey")
    await persist(session, build_rarity(set_.id, rarity=card.rarity))
    await persist(session, card)

    row = build_print(card.id)
    await persist(session, row)
    return row


@pytest_asyncio.fixture
async def store(card_print: PrintRow, session: AsyncSession) -> Catalog:
    """A real `Catalog` built over the `card_print` fixture."""
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = True,
        strict          = True,
    )
    return await builder.build()


class FakePoolManager:
    """
    Stands in for `PoolManager`, holding one pool at certainty.

    The service asks a manager for a pool by its id, so that is the
    whole surface. Building a real pool means running a walk, which
    `tests/pools` already pins. The draw suite keeps the same
    stand-in, for the same reason.
    """

    def __init__(self, pools: dict[str, PrintPool]) -> None:
        self._pools = pools

    def get_pool(self, pool_id: str, /) -> PrintPool:
        return self._pools[pool_id]


@pytest.fixture
def pools(card_print: PrintRow) -> FakePoolManager:
    """One pool holding the one print, at certainty."""
    return FakePoolManager({
        POOL_ID: PrintPool(id=POOL_ID, print_odds={card_print.id: 1.0}),
    })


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
        self.display_name   = name
        self.display_avatar = FakeAvatar(f"https://cdn.test/{id}.png")


class FakeIcons:
    """
    Stands in for `IconRegistry`.

    Returns a recognisable placeholder for anything asked for, so an
    embed renders without the registry having loaded.
    """

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get(self, key: str) -> str:
        return f":{key}:"

    def get_currency(self, currency) -> str:
        return f":{currency.value}:"

    def get_card(self, supertype, energy, subtypes) -> str:
        return f":{supertype.name.lower()}:"

    def get_expansion(self, expansion_id: str) -> str:
        return f":expansion.{expansion_id}:"

    def get_rarity(self, rarity) -> str:
        return f":{rarity.value}:"


class FakeResponse:
    """
    Records a direct reply, in place of `InteractionResponse`.

    `respond` chooses between this and the followup by asking
    `is_done()`, so both sinks write into the interaction's one `sent`
    list and a test never has to know which was used.
    """

    def __init__(self, sent: list) -> None:
        self._sent    = sent
        self.deferred = False
        self.modal    = None
        self.edited:  list[dict] = []

    def is_done(self) -> bool:
        return self.deferred

    async def defer(self, *, ephemeral: bool = False) -> None:
        self.deferred = True

    async def send_modal(self, modal) -> None:
        self.modal = modal

    async def send_message(self, **kwargs) -> None:
        self._sent.append(kwargs)

    async def edit_message(self, **kwargs) -> None:
        self.edited.append(kwargs)


class FakeFollowup:
    """
    Records a deferred reply, in place of Discord's followup webhook.

    Hands back the message it sent, the way `wait=True` does, so a
    caller that deletes its own reply has something to delete. The
    message is kept on `message`, since the deletion is the thing a
    test reads and the `sent` entry carries no trace of it.
    """

    def __init__(self, sent: list) -> None:
        self._sent   = sent
        self.message = FakeMessage()

    async def send(self, **kwargs) -> FakeMessage:
        self._sent.append(kwargs)

        return self.message


class FakeMessage:
    """What `edit_original_response` hands back, for a view to keep."""

    def __init__(self) -> None:
        self.edits: list[dict] = []
        self.deleted_after: float | None = None

    async def edit(self, **kwargs) -> None:
        self.edits.append(kwargs)

    async def delete(self, *, delay: float | None = None) -> None:
        self.deleted_after = delay


class FakeInteraction:
    """
    Stands in for `discord.Interaction`.

    `edit_original_response` writes into `sent` rather than into a sink
    of its own. `PagedView.show_page` defers and then edits, so for an
    interaction the command deferred that edit *is* the reply the
    player receives, and a view that then sends a reveal under it
    appends a second entry.

    Attributes
    ----------
    user : `FakeUser`
        Who invoked.
    client : `FakeBot`
        The bot, which the cog and the view reach through.
    sent : `list[dict]`
        One entry per reply, whichever sink sent it.
    response : `FakeResponse`
        Whether it deferred, and the direct-reply sink.
    followup : `FakeFollowup`
        The deferred-reply sink, and the message it handed back.
    message : `FakeMessage`
        What every `edit_original_response` returns.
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
        """The embed of the first reply sent, which is the screen."""
        assert self.sent, "expected a reply, got none"
        return self.sent[0]["embed"]

    @property
    def view(self):
        """The view attached to the first reply sent."""
        assert self.sent, "expected a reply, got none"
        return self.sent[0].get("view")

    @property
    def last_embed(self):
        """
        The embed of the most recent reply.

        What the claim reveal arrives as: the view edits the board back
        into place first and sends the reveal afterwards, so the
        message the player reads last is the second one.
        """
        assert self.sent, "expected a reply, got none"
        return self.sent[-1]["embed"]


class FakeBot:
    """
    Stands in for `BotClient`, over the test's own session.

    The dailies provider is the real one, reached through `FakeAPI`, so
    a test of the cog covers the binding as well as the command.

    Attributes
    ----------
    catalog : `Catalog`
        The real built catalog a granted card resolves against.
    app_config : `SimpleNamespace`
        Carries this extension's two config halves and the leveling
        section the provider binds.
    cogs_added : `list`
        Every cog `setup` added.
    """

    def __init__(
        self,
        session:  AsyncSession,
        config:   DailiesAPIConfig,
        catalog:  Catalog,
        pools:    FakePoolManager,
        leveling: LevelingAPIConfig,
        switch:   DailiesCogConfig | None = None,
    ) -> None:
        self.session = session
        self.icons   = FakeIcons()
        self.catalog = catalog
        self.pools   = pools
        self.app_config = SimpleNamespace(
            api     = api_sections(
                dailies  = config,
                leveling = leveling,
            ),
            discord = discord_sections(
                dailies = switch if switch is not None else DailiesCogConfig(
                    enabled = True,
                ),
            ),
        )

        # One `FakeAPI` in place of this suite's own service binding:
        # every provider on it is the real one.
        self.api = FakeAPI(
            session,
            config = self.app_config,
            catalog = self.catalog,
            pools   = self.pools,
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
    config:   DailiesAPIConfig,
    store:    Catalog,
    pools:    FakePoolManager,
    leveling: LevelingAPIConfig,
) -> FakeBot:
    """A `FakeBot` over the test session, catalog and pool."""
    return FakeBot(session, config, store, pools, leveling)


@pytest.fixture
def user() -> FakeUser:
    """The invoking user, with a stable Discord ID."""
    return FakeUser(920_001)


@pytest.fixture
def press(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """
    An undeferred interaction from `user`, as a component press arrives.

    `interaction` is the command's, and `@defer` has already answered
    it. A press is a fresh interaction nothing has acknowledged, which
    is the state that matters: a handler doing its slow work before it
    defers is running on a token Discord has not been told about, and
    Discord discards one after three seconds. Reusing the command's
    interaction as the press is what hid that.
    """
    return FakeInteraction(bot, user)


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """A deferred interaction from `user`, as `@defer` would leave it."""
    created = FakeInteraction(bot, user)
    created.response.deferred = True
    return created


@pytest.fixture
def cog(bot: FakeBot) -> DailyCommands:
    """The cog under test, with the extension enabled."""
    return DailyCommands(bot, bot.app_config.discord.dailies)


# ── The Player ────────────────────────────────────────────────────────────────

@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """An uncached `AccountService`, for registering a player."""
    return AccountService(session)


@pytest.fixture
def dailies(session: AsyncSession) -> DailyRepository:
    """A `DailyRepository`, for seeding the claims a board renders."""
    return DailyRepository(session)


@pytest_asyncio.fixture
async def registered(
    accounts: AccountService,
    user:     FakeUser,
) -> int:
    """
    `user`, registered.

    Returns
    -------
    `int`
        Their Discord ID.
    """
    await accounts.register(user.id, {})
    return user.id


@pytest.fixture
def rng() -> Random:
    """A seeded `Random`, so a granted card is reproducible."""
    return Random(1)
