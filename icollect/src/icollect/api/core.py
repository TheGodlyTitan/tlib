from __future__ import annotations
from typing import TYPE_CHECKING
import contextlib

from pools import PoolManager

from .content import ContentService
from .content.live import publish_catalog, live_catalog
from .accounts import (
    AccountService,
    configure_cache,
    status_cache,
)
from .economy import (
    TransactionService,
    TransactionBuffer,
    transaction_buffer,
    configure_buffer,
)
from .achievements import (
    AchievementService,
    AchievementIndex,
    achievement_index,
    configure_index,
)
from .analytics import GameAnalyticsService
from .collection import CollectionService
from .moderation import ModerationService
from .payments import (
    PaymentThrottle,
    PaymentsService,
    configure_throttle,
    payment_throttle,
)
from .settings import SettingsService
from .wishlist import WishlistService
from .grading import GradingService
from .dailies import DailyService
from .profiles import ProfileService
from .leveling import LevelingService
from .draw import (
    DrawService,
    DrawBuffer,
    draw_buffer,
)
from .maintenance import (
    AccountRetentionJob,
    TransactionFlushJob,
    DrawFlushJob,
    JobRunner,
    Job,
)

if TYPE_CHECKING:
    from typing import AsyncGenerator
    from random  import Random
    from config   import ICollectConfig
    from database import Database
    from .content import Catalog
    from .types   import ServiceGenerator


__all__ = (
    "iCollectAPI",
)


class iCollectAPI:
    """
    Everything a client needs, and nothing a client is.

    Holds the three process-scoped handles the game is built on, and
    owns the transaction boundary every service is constructed through.
    A Discord cog, a website view and a test all reach a service the
    same way, because none of them is what this object belongs to.

    The transaction is not a client's to own
    ---------------------------------------
    `get_service` reads nothing but `database`, so a Discord client was
    never the right home for it. Keeping it here is what lets a second
    client import the service layer without the first one's
    dependencies, and what lets a test open a real transaction without
    standing in for a gateway.

    Attributes
    ----------
    config : `ICollectConfig`
        The loaded, validated root config.
    database : `Database`
        The engine and session factory every transaction opens against.
    pools : `PoolManager`
        The weighted draw subsets over the live catalog. Reassigned in
        place by an admin rebuild, so nothing may capture it.
    """

    def __init__(
        self,
        config:   ICollectConfig,
        database: Database,
        pools:    PoolManager,
    ) -> None:

        self.config   = config
        self.database = database
        self.pools    = pools

        self._configure_state()
        self._jobs = JobRunner()

    # ── Process-Scoped State ──────────────────────────────────────────────────
    #
    # Six objects outlive a transaction, each a module-level singleton
    # in the package that owns it. Four are configured below, and this
    # is their only caller: a second would orphan whatever the first
    # handed out, and a cog's `setup` doing it meant a skipped or
    # excluded extension left the singleton on its unconfigured
    # default, which for the status cache was seven features querying
    # the database on every command, silently.
    #
    # The other two take no configuration. The draw buffer has no
    # section to read, and the live catalog is published rather than
    # configured: `__main__.startup` publishes it at boot and
    # `rebuild_catalog` below republishes it.
    #
    # An absent section leaves the default, which is the empty answer
    # rather than a configuration error: a game with no payments
    # section has no transfer to throttle, and one with no
    # achievements section has nothing to earn.

    def _configure_state(self) -> None:
        """Configure every process-scoped singleton from the config."""
        api = self.config.api

        if api.accounts is not None:
            configure_cache(api.accounts.cache)

        if api.payments is not None:
            configure_throttle(api.payments.cooldowns)

        if api.achievements is not None:
            configure_index(api.achievements.definitions)

        if api.economy is not None:
            configure_buffer(max_entries=api.economy.max_entries)

    # ── Maintenance ───────────────────────────────────────────────────────────
    #
    # The game's own upkeep, on a clock the entry point owns. Each job
    # was a `commands.Cog` on `discord.ext.tasks`, so none of it ran
    # without a gateway connection — including the retention sweep,
    # which honours a deletion deadline the bot already promised a
    # player.
    #
    # A job whose section is absent is not registered at all, which is
    # the same answer the providers give: there is nothing to flush if
    # nothing is configured to buffer.

    def start_jobs(self) -> int:
        """
        Register and start every configured maintenance job.

        Called by the entry point after the database, the catalog and
        the pools are built, which is the ordering each job actually
        depends on. No job waits for the gateway, because none of them
        touches it.

        Returns
        -------
        `int`
            How many jobs were registered, for the startup report.
        """
        jobs = self._build_jobs()
        for job in jobs:
            self._jobs.add(job)

        self._jobs.start()
        return len(jobs)

    async def stop_jobs(self) -> None:
        """
        Cancel every job and run its final drain.

        What replaces `cog_unload`. The entry point calls this in a
        `finally`, because a restart that skipped it would drop
        whatever an interval had buffered.
        """
        await self._jobs.stop()

    def _build_jobs(self) -> list[Job]:
        """
        Build one job per configured section.

        Returns
        -------
        `list[Job]`
            The jobs to run, in registration order.
        """
        jobs: list[Job] = []
        api  = self.config.api

        if api.accounts is not None and api.accounts.auto_purge.enabled:
            retention = api.accounts.auto_purge
            sweep     = AccountRetentionJob(self.accounts, retention)
            jobs.append(Job(
                name       = "account_retention",
                interval   = retention.interval_hours * 3600,
                run        = sweep.run,
                on_startup = retention.on_startup,
            ))

        if api.economy is not None:
            flush = TransactionFlushJob(
                self.economy,
                api.economy,
                transaction_buffer(),
            )
            jobs.append(Job(
                name     = "transaction_flush",
                interval = api.economy.flush_seconds,
                run      = flush.run,
                drain    = flush.drain,
            ))

        if api.draw is not None:
            draws = DrawFlushJob(self.draw, draw_buffer())
            jobs.append(Job(
                name     = "draw_flush",
                interval = api.draw.buffer.flush_seconds,
                run      = draws.run,
                drain    = draws.drain,
            ))

        return jobs

    # ── Services ──────────────────────────────────────────────────────────────

    @contextlib.asynccontextmanager
    async def get_service[T](
        self,
        cls: type[T],
        **kwargs,
    ) -> AsyncGenerator[T, None]:
        """
        Construct a service bound to a fresh session, committing or
        rolling back as one atomic unit.

        Opens a new `AsyncSession`, constructs `cls(session, **kwargs)`,
        and yields it for the duration of the `async with` block. If the
        block completes without raising, the session is committed; if any
        exception occurs, the session is rolled back and the exception is
        re-raised. Every service constructed this way should follow the
        convention of taking `session` as its first positional argument,
        with any additional dependencies (config, pool, catalog, etc.)
        passed through `**kwargs`.

        Parameters
        ----------
        cls : `type[T]`
            The service class to construct. Must accept `session` as its
            first positional argument.
        **kwargs
            Additional keyword arguments forwarded to `cls`'s constructor.

        Yields
        ------
        `T`
            The constructed service instance, ready for use within the
            `async with` block.
        """
        async with self.database.get_session() as session:
            try:
                yield cls(session, **kwargs)
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    # ── Rebuilds ──────────────────────────────────────────────────────────────
    #
    # Each replaces a process-scoped handle this object owns, which is
    # why they are here rather than on the admin service that used to
    # hold them: a caller that rebuilds the catalog is not performing an
    # admin action, it is replacing the API's own projection. Each
    # returns the domain result and leaves the reporting to its caller.

    async def rebuild_catalog(self) -> Catalog:
        """
        Rebuild the catalog from the database, and the pools from it.

        Both are swapped in only once both have been built, so a pool
        build that fails leaves the previous consistent pair serving
        rather than a new catalog with no pools against it.

        Returns
        -------
        `Catalog`
            The new catalog, already published. `pools` is replaced at
            the same moment.

        Raises
        ------
        `CatalogBuildError`
            If the catalog could not be built or fails its integrity
            check.
        `PoolError`
            If the pools could not be built against the new catalog. The
            previous catalog is still serving when this raises.
        """
        async with self.content() as content:
            catalog = await content.build()

        pools = PoolManager.build(catalog, self.config.pools)

        publish_catalog(catalog)
        self.pools = pools
        return catalog

    def rebuild_pools(self) -> PoolManager:
        """
        Rebuild every pool against the catalog currently in memory.

        Returns
        -------
        `PoolManager`
            The new manager, already assigned to `pools`.

        Raises
        ------
        `PoolError`
            If a pool could not be built. The previous pools are still
            serving when this raises.
        """
        catalog = live_catalog()
        pools   = PoolManager.build(catalog, self.config.pools)

        self.pools = pools
        return pools

    # ── Providers ─────────────────────────────────────────────────────────────
    #
    # One per service, each binding that service's own config section, so
    # a caller constructs a service without knowing what configures it.
    # Before these, eleven cogs each wrote their own binding:
    # `DrawService`'s was written twice, `AccountService`'s three times,
    # and the draw cog reached into the leveling section to bind a
    # dependency `DrawService` declares in code.
    #
    # `get_service` stays public above, because `DrawSimulator`, the two
    # flush tasks and the tests construct services with deliberately
    # non-default arguments.

    def accounts(self) -> ServiceGenerator[AccountService]:
        """Open an `AccountService` over the shared status cache."""
        return self.get_service(AccountService, cache=status_cache())

    def leveling(self) -> ServiceGenerator[LevelingService]:
        """Open a `LevelingService` over the configured unlock curve."""
        return self.get_service(
            LevelingService,
            unlocks = self.config.api.leveling.unlocks,
        )

    def economy(
        self,
        *,
        buffer: TransactionBuffer | None = None,
    ) -> ServiceGenerator[TransactionService]:
        """
        Open a `TransactionService` over a transaction buffer.

        Parameters
        ----------
        buffer : `TransactionBuffer` | `None`
            The buffer to drain. Defaults to the one this process
            shares; the flush task passes its own so a test can drive it
            over a buffer nothing else appends to.
        """
        return self.get_service(
            TransactionService,
            buffer = buffer if buffer is not None else transaction_buffer(),
        )

    def draw(
        self,
        *,
        buffer: DrawBuffer | None = None,
    ) -> ServiceGenerator[DrawService]:
        """
        Open a `DrawService` over the live catalog, pools and rules.

        Reads `catalog` and `pools` off this object at the point of use
        rather than capturing them, because an admin rebuild replaces
        both without a restart. The unlock curve comes from the leveling
        section, which is a dependency `DrawService` declares in code
        and the draw cog used to reach across features to bind.

        Parameters
        ----------
        buffer : `DrawBuffer` | `None`
            The buffer draws are staged in. Defaults to the one this
            process shares; the flush task passes its own.
        """
        rules    = self.config.api.draw
        leveling = self.config.api.leveling
        catalog  = live_catalog()

        return self.get_service(
            DrawService,
            catalog         = catalog,
            pools           = self.pools,
            pool_id         = rules.pool_id,
            discard_payouts = rules.discard,
            pity_rules      = rules.pity,
            recency         = rules.recency,
            rewards         = rules.rewards,
            unlocks         = leveling.unlocks,
            buffer          = buffer,
        )

    def achievements(self) -> ServiceGenerator[AchievementService]:
        """
        Open an `AchievementService` over the candidate index.

        The index is this object's, not the service's: it is built
        from the definitions once and read by every evaluation, where
        a service lives for one transaction.

        The unlock curve comes from the leveling section for the same
        reason the draw provider reads it: a reward pays XP through
        `LevelingService`, which is a dependency the service declares
        in code rather than one a caller should have to bind.

        The switch is read here, at the point of use, so the admin
        panel flipping it on the live config takes effect on the next
        evaluation. An absent section is off: there is no achievements
        feature to earn anything from.

        It is read off the client's half
        --------------------------------
        Achievements have no `game` section: every rule they carry is
        this layer's, so the switch rides on `DiscordConfig` the way
        draw's does. This is the one place the service layer reads
        that half, and it reads one bool off it — the alternative was
        every caller asking `bot.features` whether to evaluate, which
        is the question the service was given a switch to stop asking.
        """
        section = self.config.discord.achievements

        return self.get_service(
            AchievementService,
            index   = achievement_index(),
            unlocks = self.config.api.leveling.unlocks,
            enabled = section is not None and section.enabled,
        )

    def content(self) -> ServiceGenerator[ContentService]:
        """Open a `ContentService` over the live catalog."""
        section = self.config.api.content
        return self.get_service(ContentService, config=section)

    def collection(self) -> ServiceGenerator[CollectionService]:
        """Open a `CollectionService` over the live catalog."""
        catalog = live_catalog()
        return self.get_service(CollectionService, catalog=catalog)

    def wishlist(self) -> ServiceGenerator[WishlistService]:
        """Open a `WishlistService` over the live catalog and the cap."""
        catalog = live_catalog()

        return self.get_service(
            WishlistService,
            catalog     = catalog,
            max_entries = self.config.api.wishlist.max_entries,
        )

    def grading(
        self,
        *,
        rng: Random | None = None,
    ) -> ServiceGenerator[GradingService]:
        """
        Open a `GradingService` over the live catalog and the grading
        rules.

        Reads `catalog` off this object at the point of use rather than
        capturing it, because an admin rebuild replaces it without a
        restart.

        Parameters
        ----------
        rng : `Random` | `None`
            Source of randomness for the grade roll. Defaults to the
            module's shared instance, which is what production wants; a
            test passes its own seeded `Random` to drive the outcome to
            a known tier.
        """
        rules   = self.config.api.grading
        catalog = live_catalog()

        return self.get_service(
            GradingService,
            catalog   = catalog,
            slots     = rules.slots,
            costs     = rules.costs,
            durations = rules.durations,
            grades    = rules.grades,
            rng       = rng,
        )

    def dailies(
        self,
        *,
        rng: Random | None = None,
    ) -> ServiceGenerator[DailyService]:
        """
        Open a `DailyService` over the live catalog, pools and the
        dailies figures.

        Reads `catalog` and `pools` off this object at the point of use
        rather than capturing them, because an admin rebuild replaces
        both without a restart. The unlock curve comes from the leveling
        section for the same reason the draw provider reads it: a claim
        pays XP through `LevelingService`, which is a dependency the
        service declares in code rather than one a caller should have to
        bind.

        Parameters
        ----------
        rng : `Random` | `None`
            Source of randomness for the reward amounts and the card
            rolls. Defaults to the module's shared instance, which is
            what production wants; a test passes its own seeded `Random`
            to drive a payout to an exact figure.
        """
        catalog = live_catalog()

        return self.get_service(
            DailyService,
            catalog = catalog,
            pools   = self.pools,
            config  = self.config.api.dailies,
            unlocks = self.config.api.leveling.unlocks,
            rng     = rng,
        )

    def payments(self) -> ServiceGenerator[PaymentsService]:
        """
        Open a `PaymentsService` over the transfer rules and the
        process-wide throttle.
        """
        rules = self.config.api.payments

        return self.get_service(
            PaymentsService,
            transferable = rules.transferable,
            min_amount   = rules.min_amount,
            max_amount   = rules.max_amount,
            min_level    = rules.min_level,
            throttle     = payment_throttle(),
        )

    def settings(self) -> ServiceGenerator[SettingsService]:
        """Open a `SettingsService` over the settings the config shows."""
        return self.get_service(
            SettingsService,
            visible = self.config.api.settings.visible,
        )

    def profiles(self) -> ServiceGenerator[ProfileService]:
        """Open a `ProfileService`."""
        return self.get_service(ProfileService)

    def moderation(self) -> ServiceGenerator[ModerationService]:
        """Open a `ModerationService`."""
        return self.get_service(ModerationService)

    def analytics(
        self,
        *,
        window: int,
    ) -> ServiceGenerator[GameAnalyticsService]:
        """
        Open a `GameAnalyticsService` over the live catalog and pools.

        Takes `window` rather than reading it, because how many recent
        draws "recent" means is the admin panel's own setting and the
        panel is the only caller.
        """
        catalog = live_catalog()

        return self.get_service(
            GameAnalyticsService,
            catalog = catalog,
            pools   = self.pools,
            window  = window,
        )

    # ── Process-Scoped Service State ──────────────────────────────────────────
    #
    # Two one-line reads of the singletons above, kept because the
    # admin panel and the tests name them on this object. They go once
    # nothing does.

    @property
    def payment_throttle(self) -> PaymentThrottle:
        """The one `PaymentThrottle` this process shares."""
        return payment_throttle()

    @property
    def achievement_index(self) -> AchievementIndex:
        """The one `AchievementIndex` this process shares."""
        return achievement_index()
