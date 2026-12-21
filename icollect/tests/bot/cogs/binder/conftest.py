from __future__ import annotations
from typing import TYPE_CHECKING
from types import SimpleNamespace
from datetime import date
import contextlib

import pytest
import pytest_asyncio

from tests.fakes import (
    api_sections,
    FakeAPI,
)

from api.content import CatalogBuilder
from database.repositories import CopyRepository
from api.accounts import AccountService
from api.collection import (
    CollectionHoldings,
    CollectionService,
)
from api.settings import SettingsAPIConfig
from bot.cogs.binder import BinderCogConfig
from bot.cogs.binder.commands import BinderCommands
from bot.ui import (
    BinderTablePage,
    BinderMenuPage,
    BinderOptions,
    BinderScope,
    BinderView,
)
from lib.enums import (
    CardRarity,
    Setting,
)

from tests.bot.cogs.draw.conftest import (
    build_leveling_config,
    build_config,
)

from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_series,
    build_player,
    build_rarity,
    build_print,
    build_card,
    build_copy,
    build_set,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.content import Catalog
    from database.models import CardCopy, Player
    from database.types import AsyncSession


# The binder suite builds a real `Catalog` over real schema, the way
# `tests/pools` does. `CollectionHoldings` exists to resolve print IDs
# into the catalog graph and group them by the hierarchy above them, so a
# faked catalog would prove only that it reads the attributes a fake
# declares, which is not the behaviour worth pinning.


# ── The catalog ───────────────────────────────────────────────────────────────

# Two series, so the series list has something to order and something to
# exclude. The shapes that matter:
#
#   vintage / base        "solo"   1 print            a plain card
#                         "trio"   3 prints           the per-print table
#                         "unheld" 1 print            never held
#   vintage / jungle      "jungle" 1 print            a second expansion
#   modern  / modern      "modern" 1 print            a second series
#
# Collector numbers are set explicitly and out of insertion order, so a
# test can tell catalog order from database order.

@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    A small catalog spanning two series, three expansions and five
    cards, persisted to the database.

    Returns
    -------
    `dict`
        The persisted rows, keyed for assertions and for `make_copy` to
        reach into by name.
    """
    vintage = build_series(name="Vintage", release_date=_date(1999))
    modern  = build_series(name="Modern",  release_date=_date(2020))
    await persist(session, vintage, modern)

    base   = build_expansion(vintage.id, name="Base", release_date=_date(1999))
    jungle = build_expansion(
        vintage.id, name="Jungle", release_date=_date(2000),
    )
    latest = build_expansion(modern.id, name="Latest", release_date=_date(2020))
    await persist(session, base, jungle, latest)

    base_set   = build_set(base.id, printed_total="102")
    jungle_set = build_set(jungle.id, printed_total="64")
    latest_set = build_set(latest.id, printed_total="50")
    await persist(session, base_set, jungle_set, latest_set)

    # Every rarity a card in the set carries has to be configured, or a
    # strict catalog build fails integrity. One rarity each is enough
    # here.
    await persist(session, *(
        build_rarity(row.id, rarity=CardRarity.TCG_COMMON, chance=100.0)
        for row in (base_set, jungle_set, latest_set)
    ))

    # "trio" takes the lowest collector number and is created second, so
    # collector order and insertion order disagree.
    solo   = build_card(base_set.id, name="Solo", number="20")
    trio   = build_card(base_set.id, name="Trio", number="4")
    unheld = build_card(base_set.id, name="Unheld", number="99")
    jungle_card = build_card(jungle_set.id, name="Jungler", number="7")
    modern_card = build_card(latest_set.id, name="Moderner", number="1")
    await persist(session, solo, trio, unheld, jungle_card, modern_card)

    prints = {
        "solo":   build_print(solo.id),
        "trio":   build_print(trio.id),
        "trio_a": build_print(trio.id, variant="Holofoil", chance=0.5),
        "trio_b": build_print(trio.id, variant="Reverse Holo", chance=0.25),
        "unheld": build_print(unheld.id),
        "jungle": build_print(jungle_card.id),
        "modern": build_print(modern_card.id),
    }
    await persist(session, *prints.values())

    return {
        "series":     {"vintage": vintage, "modern": modern},
        "expansions": {"base": base, "jungle": jungle, "latest": latest},
        "cards": {
            "solo":   solo,
            "trio":   trio,
            "unheld": unheld,
            "jungle": jungle_card,
            "modern": modern_card,
        },
        "prints": prints,
    }


def _date(year: int) -> date:
    """A release date in `year`, so ordering is decided by the year alone."""
    return date(year, 1, 1)


@pytest_asyncio.fixture
async def store(catalog: dict, session: AsyncSession) -> Catalog:
    """A `Catalog` built over the `catalog` fixture, strictly validated."""
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = True,
        strict          = True,
    )
    return await builder.build()


# ── Players and copies ────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def player(session: AsyncSession) -> Player:
    """A persisted player to own the copies under test."""
    row = build_player()
    await persist(session, row)
    return row


@pytest.fixture
def make_copy(
    session: AsyncSession,
    catalog: dict,
    player:  Player,
) -> Callable[..., Awaitable[CardCopy]]:
    """
    Build and persist a copy of one of the catalog's prints, by name.

    `name` is a key of `catalog["prints"]`, so a test states "another
    copy of the holofoil" by repeating the name. Defaults to the
    `player` fixture as owner; pass `player_id=` for any other.
    """
    async def make(name: str, **overrides) -> CardCopy:
        print_ = catalog["prints"][name]
        row    = build_copy(
            print_.id,
            print_.card_id,
            overrides.pop("player_id", player.id),
            **overrides,
        )
        await persist(session, row)
        return row

    return make


# ── Services ──────────────────────────────────────────────────────────────────


@pytest.fixture
def service(session: AsyncSession, store: Catalog) -> CollectionService:
    """A `CollectionService` over the test session and the built store."""
    return CollectionService(session, catalog=store)


@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """
    An uncached `AccountService`, for banning and deleting a player.

    Uncached on purpose: the binder suite asserts on what the database
    holds, not on what a previous assertion cached.
    """
    return AccountService(session)


# ── Discord Doubles ───────────────────────────────────────────────────────────

# Discord has no behaviour this extension depends on beyond a handful of
# attributes, and needs a gateway to build. The icon registry is faked
# for the same reason: it loads real emoji YAML against a live
# application, and every embed here only interpolates whatever it
# returns.

class FakeUser:
    """Stands in for `discord.User`."""

    def __init__(self, id: int, name: str = "Tester") -> None:
        self.id   = id
        self.name = name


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

    def get_mascot(self, series_id: str) -> str:
        return f":mascot/{series_id}:"

    def get_expansion(self, expansion_id: str) -> str:
        return f":expansion/{expansion_id}:"

    def get_era(self, era) -> str:
        return f":era/{era.value}:"

    def get_rarity(self, rarity) -> str:
        return f":rarity/{rarity.value}:"

    def get_enum(self, member) -> str:
        return f":{type(member).__name__}/{member.name}:"

    def get_grade(self, grade) -> str:
        name = grade.name if grade is not None else "NONE"
        return f":grade/{name}:"

    def get_card(self, supertype, energy, subtypes) -> str:
        return ":card:"

    def get_currency(self, currency) -> str:
        return f":currency/{currency.value}:"


class FakeResponse:
    """
    Records a direct reply or an in-place edit, in place of
    `InteractionResponse`.

    `respond` chooses its sink by asking `is_done()`, so a direct reply
    writes into the interaction's one `sent` list. An edit lands in
    `edited` instead, because replacing a message is not answering with
    a new one.
    """

    def __init__(self, sent: list) -> None:
        self._sent    = sent
        self.deferred = False
        self.edited:  list[dict] = []

    def is_done(self) -> bool:
        return self.deferred

    async def defer(self, *, ephemeral: bool = False) -> None:
        self.deferred = True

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
    player receives.

    Attributes
    ----------
    user : `FakeUser`
        Who invoked.
    client : `FakeBot`
        The bot, which the cog reaches through.
    sent : `list[dict]`
        One entry per reply, whichever sink sent it.
    response : `FakeResponse`
        Whether it deferred, the direct-reply sink, and the edit sink.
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
        """The embed of the single reply sent, for the common assertion."""
        assert len(self.sent) == 1, f"expected one reply, got {len(self.sent)}"
        return self.sent[0]["embed"]

    @property
    def view(self):
        """The view attached to the single reply sent."""
        assert len(self.sent) == 1, f"expected one reply, got {len(self.sent)}"
        return self.sent[0].get("view")


class FakeTree:
    """
    Records what `setup` adds to the application command tree.

    The context menu is not a cog member, so the only evidence it was
    registered is this list.
    """

    def __init__(self) -> None:
        self.commands: list = []

    def add_command(self, command) -> None:
        self.commands.append(command)


class FakeBot:
    """
    Stands in for `BotClient`, over the test's own session.

    `get_service` mirrors the real one's construction without
    committing: the test session is never committed, so a rollback here
    would discard the rows the fixtures flushed rather than only a
    service's own writes.

    Attributes
    ----------
    cogs : `dict`
        What `get_cog` answers from. Empty by default, which is the
        deployment with the grading extension not loaded; a test that
        wants the copy page's contributed control puts a handle in
        here under `GRADING_COG`.
    app_config : `SimpleNamespace`
        Just enough of `ICollectConfig` for `requires_extension` to
        find the binder's switch, which the context menu carries and no
        command does.
    tree : `FakeTree`
        What `setup` registers the context menu against.
    cogs_added : `list`
        What `setup` passed to `add_cog`.
    """

    def __init__(
        self,
        session: AsyncSession,
        catalog: Catalog,
        config:  BinderCogConfig | None = None,
    ) -> None:
        self.session = session
        self.catalog = catalog
        self.icons   = FakeIcons()

        # The collection provider takes the catalog and no config. The
        # settings provider does take one, which `_show` reads to find
        # out whether somebody else's binder is open, so the API side
        # carries that section and the `app_config` here carries the
        # switch.
        #
        # The draw sections are here for the copy page's Discard, which
        # goes through the draw provider: the rules carry the payout
        # table, and the leveling one carries the unlock curve
        # `DrawService` declares in code. Both are the draw suite's own
        # builders rather than copies, so the payouts a discard asserts
        # on are the figures that suite already pins.
        self.api        = FakeAPI(
            session,
            config = SimpleNamespace(
                api = api_sections(
                    settings = SettingsAPIConfig.model_validate({
                        "visible": [Setting.PUBLIC_BINDER.value],
                    }),
                    draw     = build_config(),
                    leveling = build_leveling_config(),
                ),
            ),
            catalog = catalog,
        )
        self.app_config = SimpleNamespace(
            discord = SimpleNamespace(
                binder = config or BinderCogConfig(enabled=True),
            ),
        )
        self.tree = FakeTree()
        self.cogs: dict = {}
        self.cogs_added: list = []

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs):
        async with self.api.get_service(cls, **kwargs) as service:
            yield service

    def get_cog(self, name: str):
        """The cog registered under a name, or None for an absent one."""
        return self.cogs.get(name)


@pytest.fixture
def bot(session: AsyncSession, store: Catalog) -> FakeBot:
    """A `FakeBot` over the test session and the built store."""
    return FakeBot(session, store)


@pytest.fixture
def cog(bot: FakeBot) -> BinderCommands:
    """A `BinderCommands` cog with the extension enabled."""
    return BinderCommands(bot, BinderCogConfig(enabled=True))


@pytest.fixture
def invoker(player: Player) -> FakeUser:
    """The `player` fixture, as the Discord user invoking a command."""
    return FakeUser(player.id)


@pytest.fixture
def interaction(bot: FakeBot, invoker: FakeUser) -> FakeInteraction:
    """A deferred interaction from `invoker`, as `@defer` would leave it."""
    created = FakeInteraction(bot, invoker)
    created.response.deferred = True
    return created


# ── Holdings ──────────────────────────────────────────────────────────────────

@pytest.fixture
def load_holdings(
    session: AsyncSession,
    store:   Catalog,
) -> Callable[..., Awaitable[CollectionHoldings]]:
    """
    Read a player's copies and assemble them, through the real
    repository.

    Goes through `CopyRepository.get_by_player` rather than a
    hand-written list, so the query and the assembly are pinned against
    each other: a test that passed rows directly would not notice the
    two disagreeing about which copies a player still owns.
    """
    async def load(player_id: int) -> CollectionHoldings:
        copies = await CopyRepository(session).get_by_player(player_id)
        return CollectionHoldings.build(copies, store)

    return load


# ── Screens ───────────────────────────────────────────────────────────────────

# A page builds its own embed and its own components from what it is
# handed, so rendering one needs no view at all. All three of these are
# read by `test_table.py` and `test_menu.py`, which is why they sit
# here rather than in either.


class FakeScreen:
    """
    Stands in for `BinderView` while a page builds its components.

    A page hands the view's own methods to the controls it builds, so
    building one needs an object carrying those names. It records
    nothing: what a control does when pressed is the view's behaviour,
    which `test_caching.py` and the navigation cases drive through a
    real `BinderView`.

    That every name a page reaches for exists on the real view is
    pinned repo-wide by `tests/bot/ui/test_forwarding.py`, so this
    deliberately accepts anything rather than listing them.
    """

    def __getattr__(self, name: str):
        async def callback(*args, **kwargs) -> None:
            pass

        return callback


@pytest.fixture
def table(bot: FakeBot) -> Callable[..., BinderTablePage]:
    """
    Build a table page over some holdings, with no view behind it.

    The page builds its own embed and its own components from what it is
    handed, so rendering one needs no view; `None` stands in and the
    callbacks it would carry are never called. Rows default to every
    copy the holdings carry, which is what an unscoped table shows.
    """
    def build(
        holdings: CollectionHoldings,
        scope:    BinderScope | None   = None,
        options:  BinderOptions | None = None,
        rows      = None,
        icons     = None,
        page:     int = 0,
    ) -> BinderTablePage:
        chosen = options or BinderOptions.default()
        return BinderTablePage(
            view     = FakeScreen(),
            icons    = icons or bot.icons,
            holdings = holdings,
            scope    = scope or BinderScope(),
            options  = chosen,
            rows     = (
                chosen.apply(holdings.copies) if rows is None else rows
            ),
            page     = page,
        )

    return build


@pytest.fixture
def view(
    bot:    FakeBot,
    player: Player,
) -> Callable[..., Awaitable[BinderView]]:
    """
    Build a view over the player's real copies, read through the
    repository.

    Opened already browsing the whole collection, because that is what
    most of this module is about. A real session starts on the front
    page with no scope at all, and the menu's own cases pass
    `scope=None` to get there.

    No service factory that works: nothing here presses Refresh, and a
    view that reloaded would be testing the reload rather than the
    screens. `test_discard.py` passes both, since a discard reloads
    and the copy page offers nothing without the discard handle.
    """
    async def build(
        load_holdings,
        scope    = BinderScope(),
        grading  = None,
        service  = None,
        discards = None,
    ) -> BinderView:
        built = BinderView(
            player_id = player.id,
            icons     = bot.icons,
            service   = service,
            holdings  = await load_holdings(player.id),
            grading   = grading,
            discards  = discards,
        )
        built._scope = scope
        return built

    return build


@pytest.fixture
def menu(bot: FakeBot) -> Callable[..., BinderMenuPage]:
    """
    Build a front page over some holdings, with no view behind it.

    The page builds its own embed and components from what it is
    handed, so rendering one needs no view; `None` stands in and the
    callbacks it would carry are never called.
    """
    def build(
        holdings: CollectionHoldings,
        page:     int = 0,
    ) -> BinderMenuPage:
        return BinderMenuPage(
            view     = FakeScreen(),
            icons    = bot.icons,
            holdings = holdings,
            page     = page,
        )

    return build
