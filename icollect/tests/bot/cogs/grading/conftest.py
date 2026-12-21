from __future__ import annotations
from typing import TYPE_CHECKING
from types import SimpleNamespace
from datetime import timedelta, datetime, UTC
from random import Random
import contextlib

import pytest
import pytest_asyncio
from discord import (
    HTTPException,
    Forbidden,
    NotFound,
)

from tests.fakes import (
    discord_sections,
    api_sections,
    FakeAPI,
)

from api.content import CatalogBuilder
from api.accounts import AccountService
from api.leveling import LevelingAPIConfig
from api.grading import (
    GradingAPIConfig,
    GradingService,
    GradingBoard,
)
from api.settings import SettingsAPIConfig
from bot.cogs.grading import GradingCogConfig
from bot.cogs.grading.commands import GradingCommands
from database.repositories import (
    GradingRepository,
    BalanceRepository,
    CopyRepository,
)
from lib.enums import (
    CardRarity,
    CopyGrade,
    CopySource,
    Currency,
    Setting,
    Unlock,
)

from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_series,
    build_rarity,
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
    from api.content import Catalog
    from database.models import CardCopy
    from database.types import AsyncSession


# This suite builds a real `Catalog` over real schema, the way the
# binder's does. Every row the board renders is read off the cached
# graph — the card's name, its rarity, its expansion — so a fake would
# pin the attribute names this extension happens to read instead of the
# rendering, and the cost and duration come off that same rarity.
#
# Discord is faked, because it has no behaviour this extension depends
# on beyond a handful of attributes and needs a gateway to build.


LISTED   = CardRarity.TCG_COMMON
UNLISTED = CardRarity.TCG_RARE_HOLO

COMMON_COST     = 250
COMMON_DURATION = 900


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> GradingAPIConfig:
    """
    Build a `GradingAPIConfig`, overriding the fields a test names.

    Three slots, so a board can show a filled one, a finished one and
    an empty one at once — which is every option label the select
    builds.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `GradingAPIConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "slots": 3,
        "costs": {
            "currency":  Currency.COIN,
            "default":   500,
            "by_rarity": {LISTED: COMMON_COST},
        },
        "durations": {
            "default":   3600,
            "by_rarity": {LISTED: COMMON_DURATION},
        },
        "grades": {CopyGrade.FINE: 1},
    }
    return GradingAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def config() -> GradingAPIConfig:
    """Three slots, a priced common, and a curve that always rolls FINE."""
    return build_config()


def build_leveling_config(**overrides) -> LevelingAPIConfig:
    """
    Build the unlock curve the gate reads off the bot.

    `/grading` runs `check_unlock`, which resolves the curve through
    `bot.app_config.api.leveling`, so the suite has to carry one.
    Grading sits at level 1 here, which every registered player is
    already on, so a test about the board is not also a test about the
    gate.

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
    unlocks[Unlock.CARD_GRADING] = 1

    fields: dict[str, Any] = {"unlocks": unlocks}
    return LevelingAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def leveling() -> LevelingAPIConfig:
    """A curve granting grading at level 1, so the gate is open."""
    return build_leveling_config()


# ── Catalog ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    Two cards under one set, one at a priced rarity and one not.

    Returns
    -------
    `dict`
        The persisted print rows, keyed for the tests to reach into.
    """
    series = build_series()
    await persist(session, series)

    expansion = build_expansion(series.id)
    await persist(session, expansion)

    set_ = build_set(expansion.id)
    await persist(session, set_)

    # The strict integrity check refuses a set holding cards at a
    # rarity it does not configure, so the set declares both.
    await persist(
        session,
        build_rarity(set_.id, rarity=LISTED),
        build_rarity(set_.id, rarity=UNLISTED, chance=5.0),
    )

    common = build_card(set_.id, name="Pidgey", rarity=LISTED)
    holo   = build_card(set_.id, name="Charizard", rarity=UNLISTED)
    await persist(session, common, holo)

    common_print = build_print(common.id)
    holo_print   = build_print(holo.id)
    await persist(session, common_print, holo_print)

    return {"common": common_print, "holo": holo_print}


@pytest_asyncio.fixture
async def store(catalog: dict, session: AsyncSession) -> Catalog:
    """A real `Catalog` built over the `catalog` fixture."""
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
    """
    Stands in for `discord.User`.

    `send` is the DM sink the finished-wait sweep writes to. Set
    `closed` to raise `Forbidden` the way a player who takes no DMs
    does, or `broken` for the transient failure that is not their
    doing.
    """

    def __init__(
        self,
        id:   int,
        name: str = "Tester",
        *,
        closed: bool = False,
        broken: bool = False,
    ) -> None:
        self.id   = id
        self.name = name
        self.display_name   = name
        self.display_avatar = FakeAvatar(f"https://cdn.test/{id}.png")

        self.closed = closed
        self.broken = broken
        self.dms:   list[dict] = []

    async def send(self, **kwargs) -> None:
        if self.closed:
            raise Forbidden(FakeHTTPError(403), "cannot send to this user")

        if self.broken:
            raise HTTPException(FakeHTTPError(500), "internal server error")

        self.dms.append(kwargs)


class FakeHTTPError:
    """The response a `discord.HTTPException` reads its status off."""

    def __init__(self, status: int) -> None:
        self.status = status
        self.reason = "Fake"


class FakeIcons:
    """
    Stands in for `IconRegistry`.

    Returns a recognisable placeholder for anything asked for, so an
    embed renders without the registry having loaded. `get_grade` takes
    None as the real one does, and spells it as the ungraded icon,
    which is what the board's running rows assert on.
    """

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get(self, key: str) -> str:
        return f":{key}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get_rarity(self, rarity) -> str:
        return f":{rarity.value}:"

    def get_card(self, supertype, energy, subtypes) -> str:
        return f":{supertype.name.lower()}:"

    def get_expansion(self, expansion_id: str) -> str:
        return f":expansion.{expansion_id}:"

    def get_currency(self, currency) -> str:
        return f":{currency.value}:"

    def get_grade(self, grade) -> str:
        name = "ungraded" if grade is None else grade.name.lower()
        return f":{name}:"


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

    `edit_original_response` writes into `sent` rather than into a sink
    of its own. `PagedView.show_page` defers and then edits, so for an
    interaction the command deferred that edit *is* the reply the
    player receives — and a view that then answers with a refusal or a
    receipt appends a second entry.

    Attributes
    ----------
    user : `FakeUser`
        Who invoked.
    client : `FakeBot`
        The bot, which the cog and the view reach through.
    sent : `list[dict]`
        One entry per reply, whichever sink sent it.
    response : `FakeResponse`
        Whether it deferred, the modal sink, and the direct-reply sink.
    followup : `FakeFollowup`
        The deferred-reply sink.
    message : `FakeMessage`
        What every `edit_original_response` returns, and so what a view
        keeps for its timeout.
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

        What a refusal or a claim receipt arrives as: the view edits
        the screen back into place first and answers afterwards, so the
        message the player reads is the last one rather than the only
        one.
        """
        assert self.sent, "expected a reply, got none"
        return self.sent[-1]["embed"]


class FakeBot:
    """
    Stands in for `BotClient`, over the test's own session.

    `get_service` mirrors the real one's construction without
    committing: the test session is never committed, so a rollback here
    would discard the rows the fixtures flushed rather than only a
    service's own writes.

    The grading provider is the real one, reached through `FakeAPI`, so
    a test of the cog covers the binding as well as the command.

    Attributes
    ----------
    catalog : `Catalog`
        The real built catalog the slots resolve against.
    app_config : `SimpleNamespace`
        Carries this extension's two config halves and the leveling
        section the unlock gate reads.
    cogs_added : `list`
        Every cog `setup` added.
    users : `dict[int, FakeUser]`
        Every user the client can resolve, by ID. Empty by default; a
        test driving the sweep puts its own in.
    """

    def __init__(
        self,
        session:  AsyncSession,
        config:   GradingAPIConfig,
        catalog:  Catalog,
        leveling: LevelingAPIConfig,
        switch:   GradingCogConfig | None = None,
    ) -> None:
        self.session = session
        self.icons   = FakeIcons()
        self.catalog = catalog
        self.app_config = SimpleNamespace(
            api     = api_sections(
                grading  = config,
                leveling = leveling,
                settings = SettingsAPIConfig.model_validate({
                    "visible": [
                        Setting.CONFIRM_GRADING.value,
                        Setting.GRADING_NOTIFICATIONS.value,
                    ],
                }),
            ),
            discord = discord_sections(
                grading = switch if switch is not None else GradingCogConfig(
                    enabled = True,
                ),
            ),
        )

        # One `FakeAPI` in place of this suite's own service binding:
        # every provider on it is the real one.
        self.api = FakeAPI(
            session,
            config  = self.app_config,
            catalog = self.catalog,
        )
        self.cogs_added: list = []
        self.cogs: dict  = {}
        self.users: dict[int, FakeUser] = {}

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        async with self.api.get_service(cls, **kwargs) as service:
            yield service

    def get_user(self, player_id: int):
        """The user for an ID, or None for one the client has not seen."""
        return self.users.get(player_id)

    async def fetch_user(self, player_id: int) -> FakeUser:
        """
        The user for an ID, as the HTTP route would answer.

        Raises `NotFound` for an ID the suite never registered, which
        is what a deleted Discord account leaves behind.
        """
        user = self.users.get(player_id)

        if user is None:
            raise NotFound(FakeHTTPError(404), "unknown user")

        return user

    def get_cog(self, name: str):
        """The cog registered under a name, or None for an absent one."""
        return self.cogs.get(name)

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def bot(
    session:  AsyncSession,
    config:   GradingAPIConfig,
    store:    Catalog,
    leveling: LevelingAPIConfig,
) -> FakeBot:
    """A `FakeBot` over the test session and the built catalog."""
    return FakeBot(session, config, store, leveling)


@pytest.fixture
def user() -> FakeUser:
    """The invoking user, with a stable Discord ID."""
    return FakeUser(910_001)


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """A deferred interaction from `user`, as `@defer` would leave it."""
    created = FakeInteraction(bot, user)
    created.response.deferred = True
    return created


@pytest.fixture
def fresh(bot: FakeBot, user: FakeUser) -> FakeInteraction:
    """
    An undeferred interaction, for a component that sends a modal.

    `InteractionResponse.send_modal` is the one response that cannot
    follow a deferral, so a test driving the select's Add Card branch
    needs an interaction nothing has answered.
    """
    return FakeInteraction(bot, user)


@pytest.fixture
def cog(bot: FakeBot) -> GradingCommands:
    """The cog under test, with the extension enabled."""
    return GradingCommands(bot, bot.app_config.discord.grading)


# ── The Player ────────────────────────────────────────────────────────────────

@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """An uncached `AccountService`, for registering a player."""
    return AccountService(session)


@pytest.fixture
def balances(session: AsyncSession) -> BalanceRepository:
    """A `BalanceRepository`, for funding a player."""
    return BalanceRepository(session)


@pytest.fixture
def copies(session: AsyncSession) -> CopyRepository:
    """A `CopyRepository`, for reading a copy's state back."""
    return CopyRepository(session)


@pytest.fixture
def submissions(session: AsyncSession) -> GradingRepository:
    """A `GradingRepository`, for reading and ageing the rows written."""
    return GradingRepository(session)


@pytest_asyncio.fixture
async def registered(
    accounts: AccountService,
    balances: BalanceRepository,
    user:     FakeUser,
) -> int:
    """
    `user`, registered and funded well past any one submission.

    Returns
    -------
    `int`
        Their Discord ID.
    """
    await accounts.register(user.id, {})
    await balances.add_balance(user.id, Currency.COIN, 10_000)
    return user.id


# ── Copies And Submissions ────────────────────────────────────────────────────

@pytest.fixture
def make_owned(
    session: AsyncSession,
    catalog: dict,
) -> Callable[..., Awaitable[CardCopy]]:
    """
    Build and persist a copy the given player owns.

    Defaults to the priced common print; pass `print_="holo"` for the
    unlisted rarity, or any column of `CardCopy` to override it.
    """
    async def make(
        player_id: int,
        print_:    str = "common",
        **overrides,
    ) -> CardCopy:
        card_print = catalog[print_]
        row = build_copy(
            card_print.id,
            card_print.card_id,
            player_id,
            **({"source": CopySource.DRAWN} | overrides),
        )
        await persist(session, row)
        return row
    return make


@pytest.fixture
def service(
    session: AsyncSession,
    store:   Catalog,
    config:  GradingAPIConfig,
) -> GradingService:
    """
    A `GradingService` over the test session, for seeding submissions.

    The screens are what this suite pins, so a test that needs a board
    with something on it writes the submission through the service
    rather than driving the view to make one.
    """
    return GradingService(
        session,
        catalog   = store,
        slots     = config.slots,
        costs     = config.costs,
        durations = config.durations,
        grades    = config.grades,
        rng       = Random(1),
    )


@pytest.fixture
def load_board(
    service: GradingService,
) -> Callable[[int], Awaitable[GradingBoard]]:
    """Read a player's board through the real service."""
    async def load(player_id: int) -> GradingBoard:
        return await service.load(player_id)
    return load


@pytest.fixture
def finish(
    submissions: GradingRepository,
) -> Callable[..., Awaitable[None]]:
    """
    Age a live submission past its finish time, as the clock would.

    Reaching into the row rather than waiting: the shortest configured
    duration is fifteen minutes, and what the screens branch on is
    whether `finishes_at` has passed rather than how it came to.
    """
    async def age(player_id: int, submission_id: int) -> None:
        row = await submissions.get_submission(player_id, submission_id)
        row.finishes_at = datetime.now(UTC) - timedelta(seconds=1)
    return age
