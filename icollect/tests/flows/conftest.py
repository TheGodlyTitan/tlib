from __future__ import annotations
from typing import TYPE_CHECKING
from collections import Counter
from pathlib import Path
from random import Random
import contextlib
import shutil

import pytest
import pytest_asyncio
from discord import utils as discord_utils

from config.loaders import compose_yaml
from config import ICollectConfig
from database import Database
from api.content import ContentService
from api.content.live import publish_catalog
from pools import PoolManager
from api.core import iCollectAPI
from api.maintenance import DrawFlushJob
from api.draw import (
    DrawService,
    DrawBuffer,
)

from bot.icons import IconCoverage

from tests.bot.cogs.accounts.conftest import (
    FakeInteraction,
    FakeIcons,
    FakeUser,
)

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Any,
    )
    from contextlib import AbstractAsyncContextManager
    from types import ModuleType
    from api.content import SyncReport, Catalog


# A flow test boots the real pipeline (schema, the shipped YAML sync,
# the catalog build, the pool load) and then drives production code
# over it. Nothing is faked but Discord, which is a gateway. The root
# `session` fixture is deliberately absent: what a flow reads is what
# survives a real commit, and that fixture rolls every commit back.
#
# The Discord doubles come from the accounts cog's conftest rather than
# being written a second time. They were the driver's source in the
# first place, and they carry something the driver's copies had drifted
# without: the `edits` sink a confirmed deletion answers through.
#
# `FakeBot` is the double this directory writes, because the wiring is
# what differs: the real `iCollectAPI` over the real `Database`, with
# the catalog and pools the boot built. The three beside it extend the
# accounts doubles with what a page needs and an account command never
# did.

ROOT    = Path(__file__).resolve().parents[2]
SHIPPED = ROOT / "config" / "icollect.yml"
CONTENT = ROOT / "data" / "content"

SEED = 20260101
"""Fixed, so a draw that fails fails the same way on the next run."""

PLAYER = 900_001
"""The invoking player. One per flow, since each test gets its own file."""


# ── The Boot ──────────────────────────────────────────────────────────────────

class Boot:
    """
    What one run of the startup pipeline produced.

    Attributes
    ----------
    config : `ICollectConfig`
        The shipped config, aimed at `catalog`.
    catalog : `Path`
        A SQLite file holding the synced catalog. Copied per test
        rather than opened, so one test's writes are invisible to the
        next.
    report : `SyncReport`
        What the boot's sync reported.
    store : `Catalog`
        The catalog the boot built. Read-only, so every test shares the
        one; `env` publishes it per test, because the autouse reset
        that keeps a publish out of the next test is function-scoped.
    pools : `PoolManager`
        The pools built from that catalog, likewise shared.
    """

    def __init__(
        self,
        config:  ICollectConfig,
        catalog: Path,
        report:  SyncReport,
        store:   Catalog,
        pools:   PoolManager,
    ) -> None:
        self.config  = config
        self.catalog = catalog
        self.report  = report
        self.store   = store
        self.pools   = pools


@pytest.fixture(scope="session")
def catalog(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """
    Where the one synced catalog is written.
    """
    return tmp_path_factory.mktemp("catalog") / "catalog.db"


@pytest.fixture(scope="session")
def shipped(catalog: Path) -> ICollectConfig:
    """
    The shipped config, aimed at the scratch catalog.

    Composed off `config/icollect.yml` rather than hand-written, the
    way `tests/startup/conftest.py` composes its own: the pipeline and
    the cogs below it read some forty fields between them, and a
    namespace carrying those would keep answering after production
    renamed one.
    """
    # `compose_yaml` reads both of these out of the environment, since
    # each embeds a secret. The URL is replaced below in any case;
    # setting it here displaces the one in `.env`, which names the live
    # database file. A session-scoped fixture cannot take `monkeypatch`,
    # so the context form does the same job.
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ICOLLECT_DISCORD_TOKEN", "a-token")
        patch.setenv("ICOLLECT_DATABASE_URL", "sqlite+aiosqlite:///:memory:")
        raw = compose_yaml(SHIPPED)

    raw["database"] = raw["database"] | {
        "url":          f"sqlite+aiosqlite:///{catalog}",
        "auto_migrate": False,
    }
    # `on_startup` is off in the shipped file, because production syncs
    # on demand. The source is made absolute so the tree resolves from
    # wherever pytest was invoked.
    raw["api"]["content"] = raw["api"]["content"] | {
        "sync": raw["api"]["content"]["sync"] | {
            "source":     str(CONTENT),
            "on_startup": True,
        },
    }

    return ICollectConfig.from_dict(raw)


@pytest_asyncio.fixture(scope="session")
async def booted(
    shipped: ICollectConfig,
    catalog: Path,
) -> AsyncGenerator[Boot, None]:
    """
    One run of the real startup pipeline, shared by every flow test.

    Session-scoped because syncing the shipped catalog costs some
    twenty seconds and every flow test wants the same one. What it
    hands out is safe to share: the catalog and the pools are read-only
    projections, and the database arrives as a file each test copies
    into its own `tmp_path`. Nothing baked in here depends on a
    function-scoped reset, which is the trap a session-scoped fixture
    otherwise walks into.

    The order is `__main__.startup()`'s own: schema, content, catalog,
    pools.
    """
    store    = shipped.database
    database = Database(
        url       = store.url,
        echo      = store.echo,
        pool_size = store.pool_size,
    )
    await database.start()
    await database.create_all()
    await database.verify_schema()

    section = shipped.api.content

    async with database.get_session() as session:
        report = await ContentService(session, config=section).sync()

    async with database.get_session() as session:
        built = await ContentService(session, config=section).build()

    pools = PoolManager.build(built, shipped.pools)

    # Disposed before anything copies the file: an open connection
    # leaves a rollback journal beside it, and a copy taken mid-journal
    # is not the database.
    await database.dispose()

    yield Boot(shipped, catalog, report, built, pools)


# ── The Environment ───────────────────────────────────────────────────────────

class Env:
    """
    One flow test's own copy of the booted game.

    Attributes
    ----------
    database : `Database`
        A real `Database` over this test's own copy of the catalog, so
        a commit here commits and nothing leaks into the next test.
    api : `iCollectAPI`
        The real API over that database, carrying the booted catalog
        and pools. Every provider on it is production's.
    catalog : `Catalog`
        The catalog the boot built, published for this test.
    pools : `PoolManager`
        The booted pools.
    config : `ICollectConfig`
        The shipped config.
    buffer : `DrawBuffer`
        This test's own draw buffer, rather than the one
        `draw_buffer()` shares. The reset that empties the shared one
        is in the draw cog's conftest, not the root's, so a draw
        staged from here would still be there for the next test and
        for every suite after it.
    """

    def __init__(
        self,
        database: Database,
        api:      iCollectAPI,
        boot:     Boot,
    ) -> None:
        self.database = database
        self.api      = api
        self.catalog  = boot.store
        self.pools    = boot.pools
        self.config   = boot.config
        self.buffer   = DrawBuffer()

    async def flush_draws(self) -> int:
        """
        Write what the draws staged, through the real flush job.

        A draw appends its log row to the buffer rather than inserting
        it, so the history only exists after this has run. In
        production that is `DrawFlushJob` on its interval; here it is
        the same job, run once.
        """
        return await DrawFlushJob(self.api.draw, self.buffer).flush()

    @contextlib.asynccontextmanager
    async def draws(self) -> AsyncGenerator[DrawService, None]:
        """
        A seeded `DrawService` over a session of its own.

        Wired here rather than through `api.draw()` for one reason: the
        provider takes no `rng`, because production has nothing to
        seed. Every other argument is read off the two config sections
        the provider reads, so a renamed section fails this too.
        """
        rules    = self.config.api.draw
        leveling = self.config.api.leveling

        async with self.api.get_service(
            DrawService,
            catalog         = self.catalog,
            pools           = self.pools,
            pool_id         = rules.pool_id,
            discard_payouts = rules.discard,
            pity_rules      = rules.pity,
            recency         = rules.recency,
            rewards         = rules.rewards,
            unlocks         = leveling.unlocks,
            buffer          = self.buffer,
            rng             = Random(SEED),
        ) as service:
            yield service


@pytest_asyncio.fixture
async def env(booted: Boot, tmp_path: Path) -> AsyncGenerator[Env, None]:
    """
    The booted game, over this test's own copy of the catalog.
    """
    scratch = tmp_path / "flow.db"
    shutil.copyfile(booted.catalog, scratch)

    settings = booted.config.database
    database = Database(
        url       = f"sqlite+aiosqlite:///{scratch}",
        echo      = settings.echo,
        pool_size = settings.pool_size,
    )
    await database.start()

    # Published here rather than in `booted`: the root conftest
    # restores the shared catalog after every test, so a session-scoped
    # publish would only serve the first one.
    publish_catalog(booted.store)

    yield Env(
        database,
        iCollectAPI(
            config   = booted.config,
            database = database,
            pools    = booted.pools,
        ),
        booted,
    )

    await database.dispose()


# ── Discord ───────────────────────────────────────────────────────────────────

class FlowIcons(FakeIcons):
    """
    `FakeIcons`, permissive about which lookup it is asked for.

    The accounts doubles answer `get_ui`, `get` and `get_toggle`; the
    catalog and profile pages also ask for mascots, eras, rarities and
    card types, and the admin panel reads the two registry totals. A
    real `IconRegistry` is not an option offline, because `load()`
    fetches the application emoji from Discord.
    """

    total    = 0
    coverage = IconCoverage()

    def __getattr__(self, name: str):
        if not name.startswith("get_"):
            raise AttributeError(name)

        placeholder = f":{name[4:]}:"
        return lambda *args, **kwargs: placeholder


class FlowInteraction(FakeInteraction):
    """
    `FakeInteraction`, with the sink a `PagedView` renders through.

    `show_page` answers through `edit_original_response`, which the
    accounts doubles have no use for: that extension replies through
    the followup.

    Attributes
    ----------
    edited : `list[dict]`
        One entry per render, holding the embed and the view.
    """

    def __init__(self, bot: FakeBot, user: FakeUser) -> None:
        super().__init__(bot, user)
        self.edited: list[dict] = []

    async def edit_original_response(self, **kwargs):
        self.edited.append(kwargs)
        return None

    @property
    def embed(self):
        """The embed of the latest render, for the common assertion."""
        assert self.edited, "nothing was rendered"
        return self.edited[-1]["embed"]


class FakeTree:
    """Stands in for `CommandTree`, recording what `setup` registered."""

    def __init__(self) -> None:
        self.commands: list = []

    def add_command(self, command, **kwargs) -> None:
        self.commands.append(command)


class FakeBot:
    """
    Stands in for `BotClient`, over the real API.

    Every other suite's `FakeBot` carries a `get_service` of its own,
    because its session is the root fixture's and a commit there would
    be rolled back. A flow has no such session, so this one does what
    `BotClient.get_service` does: forward to `iCollectAPI`, which opens
    a session per call and commits it. What the next read sees is then
    what production would have left behind.

    The gateway half is all placeholder. `guilds`, `shard_count`,
    `latency`, `extensions` and `started_at` are what the admin panel's
    bot section reports, and a flow has no gateway to read them from.

    Attributes
    ----------
    icons : `FlowIcons`
        A placeholder for each icon an embed asks for.
    app_config : `ICollectConfig`
        The shipped config, which every switch is read off.
    api : `iCollectAPI`
        The real API, with the booted catalog and pools.
    db : `Database`
        This test's own database, as `BotClient.db` forwards it.
    pools : `PoolManager`
        The booted pools, as `BotClient.pools` forwards them.
    tree : `FakeTree`
        What an extension's `setup` registered, for the ones that
        register a context menu.
    cogs_added : `list`
        Every cog handed to `add_cog`.
    cogs : `dict[str, object]`
        Cogs `get_cog` resolves, which is how the catalog reaches the
        wishlist. Empty by default, so the catalog renders without a
        wishlist control.
    command_uses : `Counter[str]`
        The in-memory command tally the admin panel reports.
    """

    def __init__(self, env: Env) -> None:
        self.icons      = FlowIcons()
        self.app_config = env.config
        self.api        = env.api
        self.db         = env.database
        self.pools      = env.pools
        self.tree       = FakeTree()
        self.cogs_added: list = []
        self.cogs: dict[str, object] = {}
        self._ready = True

        self.guilds:      list = []
        self.shard_count: int  = 1
        self.latency:     float = 0.05
        self.extensions:  dict[str, object] = {}
        self.started_at = discord_utils.utcnow()
        self.command_uses: Counter[str] = Counter()

    def get_service[T](
        self,
        cls: type[T],
        **kwargs,
    ) -> AbstractAsyncContextManager[T]:
        """Forward to `iCollectAPI.get_service`, as `BotClient` does."""
        return self.api.get_service(cls, **kwargs)

    def get_cog(self, name: str):
        return self.cogs.get(name)

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)

    async def wait_until_ready(self) -> None:
        return None


@pytest.fixture
def bot(env: Env) -> FakeBot:
    """
    The bot every cog in a flow is registered against.
    """
    return FakeBot(env)


@pytest.fixture
def user() -> FakeUser:
    """
    The invoking player.
    """
    return FakeUser(PLAYER)


@pytest.fixture
def interaction(bot: FakeBot, user: FakeUser) -> FlowInteraction:
    """
    An interaction from `user`, through `bot`.
    """
    return FlowInteraction(bot, user)


# ── Helpers ───────────────────────────────────────────────────────────────────

async def load(extension: ModuleType, bot: FakeBot) -> Any:
    """
    Register an extension through its own `setup`, and return its cog.

    The extension's `setup` is what binds a cog to its config sections
    and, for accounts, to the status cache `iCollectAPI` configured, so
    a flow that built the cog itself would be asserting against its own
    wiring rather than the one production loads.

    Parameters
    ----------
    extension : `ModuleType`
        The cog package, which exports `setup`.

    Returns
    -------
    `Any`
        The last cog `setup` added.
    """
    await extension.setup(bot)
    return bot.cogs_added[-1]


async def run(command, cog, interaction, **parameters) -> None:
    """
    Run an app command's body, bypassing its checks and `@defer`.

    The same seam `tests/bot/cogs/accounts/test_commands.py` uses: the
    decorators are exercised where they live, and `@defer` needs a real
    interaction response to answer.

    Parameters
    ----------
    **parameters
        What the user filled in, by the command's own Python parameter
        names rather than its `rename` values.
    """
    await command.callback(cog, interaction, **parameters)
