from __future__ import annotations
from typing import TYPE_CHECKING
from types import SimpleNamespace
from random import Random
import contextlib

import pytest
import pytest_asyncio
from sqlalchemy import event
from discord import HTTPException

from api.content import (
    CatalogBuilder,
)
from pools import PrintPool
from database.repositories.players.settings import COLUMN_SETTINGS
from lib.enums import (
    SeriesCategory,
    SeriesEra,
    ExpansionType,
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
    PrintFlags,
    Unlock,
)

from bot.checks import cooldown
from api.draw import (
    DrawAPIConfig,
    DrawService,
    DrawBuffer,
    draw_buffer,
)
from bot.cogs.draw import DrawCogConfig
from bot.cogs.draw.commands import DrawCommands
from api.settings import SettingsAPIConfig
from api.leveling import LevelingAPIConfig

from tests.fakes import (
    api_sections,
    FakeAPI,
)
from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_series,
    build_rarity,
    build_player,
    build_print,
    build_card,
    build_set,
)

if TYPE_CHECKING:
    from typing import Any, AsyncGenerator, Generator, Awaitable, Callable
    from api.content import Catalog
    from database.models import Player
    from database.types import AsyncSession


# The draw suite runs against a real `Catalog` built by `CatalogBuilder`
# from the real schema, and against real repositories on in-memory SQLite —
# `engine` and `session` come from the root conftest. A draw's whole job is
# to read the catalog graph and write six rows in the right order, and a
# faked catalog or repository layer would only prove the service calls
# the methods the fake declares.
#
# Pools are the exception, and deliberately: `PrintPool` takes an odds
# mapping directly, so a test can state the exact odds it wants rather than
# deriving them through a walk. What a walk produces is `tests/pools`'
# subject, not this suite's.


# ── Cooldown ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_draw_buckets() -> None:
    """
    Empty the shared cooldown buckets before every test.

    `cooldown._BUCKETS` holds one bucket per player for the whole
    process. A bucket left behind by one test would rate-limit the
    next one's draw.
    """
    cooldown._BUCKETS.clear()


# ── The Buffer ────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset_draw_buffer() -> Generator[None, None, None]:
    """
    Empty the shared draw buffer around every test.

    A `DrawService` built without one of its own appends to the
    process-wide buffer, so a draw in one test would otherwise be
    flushed by another, and a test asserting on `pending` would count
    entries it never caused.
    """
    buffer = draw_buffer()

    buffer.clear()
    yield
    buffer.clear()


@pytest.fixture
def buffer() -> DrawBuffer:
    """The shared buffer every service in this suite appends to."""
    return draw_buffer()


# ── Catalog ───────────────────────────────────────────────────────────────────
#
# Four cards across two sets, spanning what the draw system reads: a common
# and an uncommon (pity counters), a rare holo with a chase variant (reward
# multipliers, colour tiers, reveal), and a second set so expansion display
# has something to resolve through.

CARD_IDS = ("core-1", "core-2", "core-3", "holo-4")
PRINT_IDS = ("core-1", "core-2", "core-3", "holo-4", "holo-4a")


@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    A small, valid catalog persisted to the database.

    Kept minimal but integrity-clean: every card has a primary print, every
    set configures a chance for the rarities its cards carry, and every
    expansion has a non-subset set — the four things `CatalogBuilder` refuses
    a catalog for.

    Returns
    -------
    `dict`
        The persisted rows, keyed for tests to reach into.
    """
    series = build_series(
        id="s_main", name="Main", weight=1.0,
        category=SeriesCategory.OFFICIAL, era=SeriesEra.VINTAGE,
    )
    await persist(session, series)

    expansion = build_expansion(
        series.id, id="e_main", name="Main Expansion", code="ME",
        type=ExpansionType.REGULAR, weight=1.0,
    )
    await persist(session, expansion)

    core = build_set(expansion.id, id="set_core", name="Core", weight=1.0)
    holo = build_set(
        expansion.id, id="set_holo", name="Holos", weight=1.0, is_subset=True
    )
    await persist(session, core, holo)

    await persist(
        session,
        build_rarity(core.id, rarity=CardRarity.TCG_COMMON, chance=70.0),
        build_rarity(core.id, rarity=CardRarity.TCG_UNCOMMON, chance=25.0),
        build_rarity(core.id, rarity=CardRarity.TCG_RARE, chance=5.0),
        build_rarity(holo.id, rarity=CardRarity.TCG_RARE_HOLO, chance=100.0),
    )

    common = build_card(
        core.id, id="core-1", name="Pikachu", number="1", weight=1.0,
        rarity=CardRarity.TCG_COMMON, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.LIGHTNING,
        artist="Alpha",
    )
    uncommon = build_card(
        core.id, id="core-2", name="Bulbasaur", number="2", weight=1.0,
        rarity=CardRarity.TCG_UNCOMMON, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.GRASS,
        artist="Beta",
    )
    rare = build_card(
        core.id, id="core-3", name="Potion", number="3", weight=1.0,
        rarity=CardRarity.TCG_RARE, supertype=CardSupertype.TRAINER,
        subtypes=CardSubtypes.ITEM, energy=CardEnergy.NONE,
        artist="Alpha",
    )
    holo_card = build_card(
        holo.id, id="holo-4", name="Charizard", number="4", weight=1.0,
        rarity=CardRarity.TCG_RARE_HOLO, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.FIRE,
        artist="Gamma",
    )
    cards = (common, uncommon, rare, holo_card)
    await persist(session, *cards)

    await persist(
        session,
        build_print(common.id, chance=100.0),
        build_print(uncommon.id, chance=100.0),
        build_print(rare.id, chance=100.0),
        build_print(holo_card.id, chance=80.0),
        build_print(
            holo_card.id, id="holo-4a", variant="Holofoil",
            chance=20.0, flags=PrintFlags.CHASE,
        ),
    )

    return {
        "series":    series,
        "expansion": expansion,
        "core":      core,
        "holo":      holo,
        "common":    common,
        "uncommon":  uncommon,
        "rare":      rare,
        "holo_card": holo_card,
    }


@pytest_asyncio.fixture
async def store(catalog, session: AsyncSession) -> Catalog:
    """
    A strictly-validated `Catalog` over the `catalog` fixture.
    """
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = True,
        strict          = True,
    )
    return await builder.build()


# ── Pools ─────────────────────────────────────────────────────────────────────

class FakePoolManager:
    """
    Stands in for `PoolManager`, holding pools a test states outright.

    `DrawRoller` asks a manager two things — does it hold this id, and give
    me that pool — so that is the whole surface. Building real pools would
    mean running a walk, which makes a draw test depend on odds arithmetic
    that `tests/pools` already pins.
    """

    def __init__(self, pools: dict[str, PrintPool]) -> None:
        self._pools = pools

    def __contains__(self, pool_id: object) -> bool:
        return pool_id in self._pools

    def get_pool(self, pool_id: str, /) -> PrintPool:
        return self._pools[pool_id]


@pytest.fixture
def make_pool() -> Callable[..., PrintPool]:
    """
    Build a `PrintPool` with exact odds.

    With no odds given, every print in the catalog is equally likely — the
    usual case, where a test cares which print came back rather than how
    likely it was.
    """
    def make(pool_id: str = "drawpool", **odds: float) -> PrintPool:
        if not odds:
            share = 1.0 / len(PRINT_IDS)
            odds = {print_id: share for print_id in PRINT_IDS}
        return PrintPool(id=pool_id, print_odds=dict(odds))
    return make


@pytest.fixture
def pools(make_pool) -> FakePoolManager:
    """
    A manager holding a standard pool and a pity pool.

    The pity pool is the two holo prints — the point of a pity pool being
    that it cannot return the commons that built the streak.
    """
    return FakePoolManager({
        "drawpool": make_pool(),
        "pitypool": make_pool("pitypool", **{"holo-4": 0.8, "holo-4a": 0.2}),
    })


@pytest.fixture
def make_pools(make_pool) -> Callable[..., FakePoolManager]:
    """
    Build a pool manager from odds, stated per pool.

    The shape nearly every draw test wants: a standard pool narrowed to the
    print under test, and optionally a pity pool.

        make_pools({"core-1": 1.0})
        make_pools({"core-1": 1.0}, pity={"holo-4": 1.0})
    """
    def make(
        draw: dict[str, float] | None = None,
        *,
        pity: dict[str, float] | None = None,
    ) -> FakePoolManager:
        pools = {"drawpool": make_pool("drawpool", **(draw or {}))}
        if pity is not None:
            pools["pitypool"] = make_pool("pitypool", **pity)
        return FakePoolManager(pools)
    return make


@pytest.fixture
def empty_pools(make_pool) -> FakePoolManager:
    """
    A manager whose standard pool holds nothing drawable.

    Zero odds rather than no entries: a pool that lists prints but can roll
    none of them is the case that used to pass an emptiness check and then
    fail inside the roll.
    """
    return FakePoolManager({
        "drawpool": PrintPool(id="drawpool", print_odds={"core-1": 0.0}),
    })


# ── Config ────────────────────────────────────────────────────────────────────

def config_kwargs(config: DrawAPIConfig, /) -> dict[str, Any]:
    """
    Spread one `DrawAPIConfig` into the values `DrawService` takes.

    The service takes each value individually; a test still builds a
    whole config, because that is what `build_config` and the suite's
    per-section overrides speak.

    Parameters
    ----------
    config : `DrawAPIConfig`
        The config to read.

    Returns
    -------
    `dict[str, Any]`
        Keyword arguments for `DrawService`.
    """
    return {
        "pool_id":         config.pool_id,
        "discard_payouts": config.discard,
        "pity_rules":      config.pity,
        "recency":         config.recency,
        "rewards":         config.rewards,
    }


def build_config(**overrides: Any) -> DrawAPIConfig:
    """
    Build a `DrawAPIConfig` with every section populated.

    The rules half — what a draw rolls against, what it pays, how
    often it may be asked for and what scores a cadence as scripted.
    Overrides merge per-section, so a test names only the field it
    turns on:

        build_config(pity={"enabled": False})

    Parameters
    ----------
    **overrides
        Per-section dicts merged over the defaults.

    Returns
    -------
    `DrawAPIConfig`
        The validated config.
    """
    sections: dict[str, Any] = {
        "pool_id": "drawpool",
        "buffer":  {"flush_seconds": 15.0},
        "cooldown": {
            "rate":         1,
            "per_seconds":  10.0,
            "owner_bypass": True,
        },
        "antibot": {
            # Off by default so a command test exercises the draw
            # itself; the detector suite builds its own.
            "enabled":     False,
            "threshold":   0.85,
            "dry_run":     False,
            "grace_draws": 10,
            "heuristics": {
                "sample_size":       8,
                "min_samples":       4,
                "regularity_weight": 0.6,
                "promptness_weight": 0.25,
                "volume_weight":     0.15,
                "volume_per_hour":   300,
                "promptness_grace":  2.0,
            },
        },
        "rewards": {
            # Deliberately fixed rather than ranged, so a payout is an exact
            # number a test can assert on without seeding anything.
            "rarity_rewards": {
                "tcg_common":    {"xp": 1, "currencies": {"coin": 2}},
                "tcg_uncommon":  {"xp": 2, "currencies": {"coin": 5}},
                "tcg_rare":      {"xp": 4, "currencies": {"coin": 10}},
                "tcg_rare_holo": {"xp": 10, "currencies": {"coin": 20}},
            },
            "variant_multipliers": [
                {"name": "Holofoil", "mult": 2.0},
            ],
            "variant_rewards": [
                {"name": "Holofoil", "currencies": {"shinedust": 5}},
            ],
            "bonus_rewards": {},
        },
        "discard": {
            # Fixed per rarity, so a payout is an exact number a test can
            # assert on. `tcg_rare` is deliberately absent: a rarity the
            # table does not list pays nothing.
            "coins": {
                "tcg_common":    2,
                "tcg_uncommon":  5,
                "tcg_rare_holo": 25,
            },
        },
        "pity": {
            "enabled":   True,
            "pool_id":   "pitypool",
            "threshold": 3,
            "counters":  ["tcg_common"],
        },
        "recency": {
            "player": {"enabled": False, "window": 5, "scope": "card"},
            "global": {"enabled": False, "window": 5, "scope": "print"},
            "max_attempts": 10,
        },
    }

    return DrawAPIConfig.model_validate(_merged(sections, overrides))


def build_cog_config(**overrides: Any) -> DrawCogConfig:
    """
    Build a `DrawCogConfig` with every section populated.

    Overrides merge per-section, the same as `build_config`'s:

        build_cog_config(reveal={"enabled": True})

    Parameters
    ----------
    **overrides
        Per-section dicts merged over the defaults.

    Returns
    -------
    `DrawCogConfig`
        The validated config.
    """
    sections: dict[str, Any] = {
        "enabled": True,
        "challenge": {
            "options":  4,
            "attempts": 2,
            "timeout":  60.0,
        },
        "reveal": {
            "enabled":   False,
            "image_url": "assets/card_backside.png",
            "threshold": 1000,
        },
        "broadcast": {
            "enabled":    False,
            "channel_id": 1234567890123456789,
            "threshold":  1000000,
        },
        # One recognisable colour per tier, so a test can tell which tier
        # an embed was coloured for. The shipped palette is `test_config`'s
        # subject, not this one's.
        "colors": {f"tier_{tier}": f"#00000{tier}" for tier in range(9)},
    }

    return DrawCogConfig.model_validate(_merged(sections, overrides))


def _merged(
    sections:  dict[str, Any],
    overrides: dict[str, Any],
) -> dict[str, Any]:
    """
    Merge per-section overrides over a mapping of defaults.
    """
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(sections.get(key), dict):
            sections[key] = sections[key] | value
        else:
            sections[key] = value
    return sections


@pytest.fixture
def config() -> DrawAPIConfig:
    """
    A `DrawAPIConfig` over the suite's fixed rewards and discards.
    """
    return build_config()


@pytest.fixture
def cog_config() -> DrawCogConfig:
    """
    A `DrawCogConfig` with reveal and broadcast both off.

    Off by default so a view test exercises the result itself; the
    suites for those two build their own.
    """
    return build_cog_config()


# ── Service ───────────────────────────────────────────────────────────────────

@pytest.fixture
def rng() -> Random:
    """
    A seeded `Random`, so pool rolls and reward rolls are reproducible.
    """
    return Random(20260927)


@pytest.fixture
def service(
    session: AsyncSession,
    store:   Catalog,
    pools:   FakePoolManager,
    config:  DrawAPIConfig,
    rng:     Random,
) -> DrawService:
    """
    A `DrawService` over the test session, catalog and pools.
    """
    leveling = build_leveling_config()

    return DrawService(
        session,
        catalog = store,
        pools   = pools,
        unlocks = leveling.unlocks,
        rng     = rng,
        **config_kwargs(config),
    )


@pytest.fixture
def make_service(
    session: AsyncSession,
    store:   Catalog,
    rng:     Random,
) -> Callable[..., DrawService]:
    """
    Build a `DrawService` with a config or pools of the test's choosing.
    """
    def make(
        *,
        config: DrawAPIConfig | None = None,
        pools:  FakePoolManager | None = None,
        **config_overrides: Any,
    ) -> DrawService:
        resolved = config if config is not None else build_config(**config_overrides)
        leveling   = build_leveling_config()

        return DrawService(
            session,
            catalog = store,
            pools   = pools if pools is not None else _default_pools(),
            unlocks = leveling.unlocks,
            rng     = rng,
            **config_kwargs(resolved),
        )
    return make


@pytest.fixture
def flush_draws(make_service) -> Callable[[], Awaitable[int]]:
    """
    Write the buffered draw entries and report how many landed.

    What a test asserting on `draw_history` calls after the draw. A
    draw leaves its log row in the buffer, so the table holds nothing
    until this runs — in production that is `DrawFlushJob` on its
    interval, on a session of its own. Goes through the real service,
    so it exercises the path the job drives rather than a shortcut
    around it.
    """
    async def flush() -> int:
        return await make_service().flush()
    return flush


def build_leveling_config() -> LevelingAPIConfig:
    """
    A levels config for the XP a draw pays.

    The draw suite asserts XP and currency, never unlocks, but
    `DrawService` grants through `LevelingService` now and that needs a
    curve. Derived from the enum's own order rather than restating
    the shipped table, which is the same mapping and cannot drift
    from it when a member is added.
    """
    return LevelingAPIConfig(
        unlocks = {
            unlock: level
            for level, unlock in enumerate(Unlock, start=1)
        },
    )


def _default_pools() -> FakePoolManager:
    """A manager matching the `pools` fixture, for `make_service`."""
    share = 1.0 / len(PRINT_IDS)
    return FakePoolManager({
        "drawpool": PrintPool(
            id="drawpool",
            print_odds={print_id: share for print_id in PRINT_IDS},
        ),
        "pitypool": PrintPool(
            id="pitypool",
            print_odds={"holo-4": 0.8, "holo-4a": 0.2},
        ),
    })


# ── Players ───────────────────────────────────────────────────────────────────

@pytest.fixture
def make_player(session: AsyncSession) -> Callable[..., Any]:
    """
    Build and persist a player.

    Needed alongside `player` for the recency windows: telling a
    player-scoped window from a global one requires a *second* player whose
    draws the first should or should not see.
    """
    async def make(**overrides) -> Player:
        row = build_player(**overrides)
        await persist(session, row)
        return row
    return make


@pytest_asyncio.fixture
async def player(session: AsyncSession) -> Player:
    """
    A persisted player to draw as.

    Only the row is created — no level, balance or pity records. Those
    arrive on first write, which is what the v3 repositories do, and a
    draw's first write is exactly the path worth exercising.
    """
    row = build_player()
    await persist(session, row)
    return row


# ── The Cog ───────────────────────────────────────────────────────────────────

# The cog harness, for the tests about what a draw *says* rather than
# what it writes. The services behind it are the real ones over the
# test session, through `FakeAPI`, so a setting a command reads is
# read out of a real row. Discord is the only thing faked, because it
# is a gateway.


class FakeIcons:
    """Stands in for `IconRegistry`: every lookup is a token."""

    def get(self, key: str) -> str:
        return f":{key}:"

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get_currency(self, currency) -> str:
        return f":{currency.value}:"

    def get_rarity(self, rarity) -> str:
        return f":{rarity.value}:"

    def get_expansion(self, expansion_id: str) -> str:
        return f":{expansion_id}:"

    def get_pokeball(self, ball) -> str:
        return f":{ball.value}:"

    def get_card(self, supertype, energy, subtypes) -> str:
        return ":card:"


class FakeCommandUser:
    """
    Stands in for `discord.User`, recording what it was DM'd.

    Attributes
    ----------
    open_dms : `bool`
        Whether `send` delivers. False raises the way a player who has
        closed their DMs does.
    dms : `list[dict]`
        One entry per direct message that landed.
    """

    def __init__(self, id: int, *, open_dms: bool = True) -> None:
        self.id       = id
        self.name     = "Tester"
        self.mention  = f"<@{id}>"
        self.open_dms = open_dms
        self.dms: list[dict] = []

    async def send(self, **kwargs) -> None:
        if not self.open_dms:
            raise HTTPException(
                SimpleNamespace(status=403, reason="Forbidden"),
                "closed",
            )
        self.dms.append(kwargs)


class FakeCommandResponse:
    def __init__(self, sent: list) -> None:
        self._sent    = sent
        self.deferred = True

    def is_done(self) -> bool:
        return self.deferred

    async def defer(self, **kwargs) -> None:
        self.deferred = True

    async def send_message(self, **kwargs) -> None:
        self._sent.append(kwargs)


class FakeCommandFollowup:
    def __init__(self, sent: list) -> None:
        self._sent = sent

    async def send(self, **kwargs):
        self._sent.append(kwargs)
        return None


class FakeCommandInteraction:
    """
    Stands in for `discord.Interaction` on a deferred command.

    Attributes
    ----------
    sent : `list[dict]`
        One entry per message answered on the interaction, which is
        the channel destination.
    """

    def __init__(self, bot, user: FakeCommandUser) -> None:
        self.user     = user
        self.client   = bot
        self.sent:     list[dict] = []
        self.response = FakeCommandResponse(self.sent)
        self.followup = FakeCommandFollowup(self.sent)
        self.command  = None


class FakeBroadcastChannel:
    """Records what the broadcast posted, in place of a channel."""

    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send(self, **kwargs) -> None:
        self.sent.append(kwargs)


class FakeDrawBot:
    """
    Stands in for `BotClient`, over the test's session and pools.

    `api` is the real provider set through `FakeAPI`, so a service the
    cog opens is the real one over rows the fixtures wrote.
    """

    def __init__(
        self,
        session:    AsyncSession,
        pools:      FakePoolManager,
        cog_config: DrawCogConfig,
        rules:      DrawAPIConfig,
        catalog:    Catalog,
        visible:    list[str],
    ) -> None:
        self.session = session
        self.pools   = pools
        self.catalog = catalog
        self.icons   = FakeIcons()

        self.api = FakeAPI(
            session,
            config = SimpleNamespace(
                api = api_sections(
                    settings = SettingsAPIConfig.model_validate({
                        "visible": visible,
                    }),
                    draw     = rules,
                    leveling = build_leveling_config(),
                ),
            ),
            pools   = pools,
            catalog = catalog,
        )
        self.app_config = SimpleNamespace(
            discord = SimpleNamespace(draw=cog_config),
        )
        self.channel = FakeBroadcastChannel()

    def get_channel(self, channel_id: int):
        return self.channel


@pytest.fixture
def draw_bot(
    session:    AsyncSession,
    pools:      FakePoolManager,
    cog_config: DrawCogConfig,
    config:     DrawAPIConfig,
    store:      Catalog,
) -> FakeDrawBot:
    """A `FakeDrawBot` over the test session, with every setting listed."""
    return FakeDrawBot(
        session,
        pools,
        cog_config,
        config,
        store,
        visible = [setting.value for setting in COLUMN_SETTINGS],
    )


@pytest.fixture
def cog(draw_bot: FakeDrawBot, config: DrawAPIConfig) -> DrawCommands:
    """A `DrawCommands` cog over the suite's rules and the fake client."""
    return DrawCommands(draw_bot, config)


@pytest.fixture
def invoker(player) -> FakeCommandUser:
    """The `player` fixture, as the Discord user who drew."""
    return FakeCommandUser(player.id)


@pytest.fixture
def statements(engine) -> Generator[list[str], None, None]:
    """
    Every SQL statement the test issues, in order.

    What a test counting queries reads. Attached to the sync engine
    behind the async one, because that is where SQLAlchemy emits the
    event.
    """
    recorded: list[str] = []

    def record(conn, cursor, statement, parameters, context, many) -> None:
        recorded.append(statement)

    target = engine.sync_engine
    event.listen(target, "before_cursor_execute", record)
    try:
        yield recorded
    finally:
        event.remove(target, "before_cursor_execute", record)


@pytest.fixture
def command_interaction(
    draw_bot: FakeDrawBot,
    invoker:  FakeCommandUser,
) -> FakeCommandInteraction:
    """A deferred interaction from `invoker`, as `@defer` leaves it."""
    return FakeCommandInteraction(draw_bot, invoker)
