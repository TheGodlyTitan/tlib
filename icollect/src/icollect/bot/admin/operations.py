from __future__ import annotations
from typing import TYPE_CHECKING
from io import BytesIO
import logging

from discord.ext.commands import ExtensionError
from discord import File

from bot.utils import perf_timer

from api.content import (
    CatalogBuildError,
    ContentError,
    SyncReport,
)
from pools import PoolError
from bot.errors import IconError

from .types import OperationResult

if TYPE_CHECKING:
    from bot.client import BotClient
    from bot.icons import IconCoverage


__all__ = (
    "OperationsService",
)


LOG = logging.getLogger(__name__)


class OperationsService:
    """
    Re-runs the startup pipeline's stages against a live bot.

    Content sync, catalog build and pool build all already exist and
    are already idempotent: `__main__.startup` runs exactly these three
    in exactly this order. What this adds is the ability to run one of
    them after editing YAML without restarting the process, which is
    the difference between a config change taking effect in seconds and
    taking effect at the next deploy.

    Why a catalog rebuild also rebuilds the pools
    ---------------------------------------------
    A pool holds a `RateWalker` bound to the catalog it was built from,
    so pools built against the old catalog keep resolving prints
    against it after the catalog is replaced. The two would silently
    disagree, and `DrawRoller` raises `DrawPoolInconsistencyError` when
    a rolled print is absent from the catalog. Rebuilding the pools from
    the new catalog is not a courtesy, it is what keeps the pair
    consistent.

    For the same reason pools are always rebuilt with `PoolManager.build`
    rather than `PoolManager.rebuild`: `rebuild` re-runs the definitions
    against the catalog the manager was born with, which after a publish
    is the stale one.

    The one task that is not a startup stage
    ----------------------------------------
    `reload_extension` reloads one extension's modules instead of
    re-running a pipeline stage. It is here rather than beside the enabled
    switch because the two do opposite things: the switch refuses an
    extension's commands and leaves its code alone, while a reload
    replaces the code and leaves the switch where it was.

    Three of its six tasks belong elsewhere
    ---------------------------------------
    `rebuild_catalog` and `rebuild_pools` each replace a process-scoped
    handle, so `iCollectAPI` owns them and this class renders what they
    return. `sync_content` goes through `bot.api.content()`, which owns
    both directions of the pipeline. What is left is genuinely the
    client's: `reload_extension` replaces a cog's modules,
    `rebuild_icons` reloads the emoji registry, and `pool_report` wraps
    a pool dump in a `discord.File`.

    No session, so no transaction
    -----------------------------
    Nothing here reads or writes a table any more, so this is
    constructed directly rather than through `iCollectAPI.get_service`,
    the way `DrawSimulator` already is. A session that issues no
    statement takes no connection and begins no transaction, so there
    was never an empty commit to avoid; reloading a cog is simply not a
    database operation. The one task that is opens a `ContentService`
    of its own.
    """

    def __init__(self, bot: BotClient) -> None:
        self._bot = bot

    # ── Content ───────────────────────────────────────────────────────────────

    async def sync_content(self) -> OperationResult:
        """
        Re-run the YAML content sync, and report what it wrote.

        Does not touch the catalog: the sync writes rows, and the
        catalog in memory is still the one built from the previous rows.
        Rebuild the catalog afterwards to see the change in-bot, which
        the result says rather than doing it silently and making one
        button two actions.

        Returns
        -------
        `OperationResult`
            Per-scope tallies, plus failure and warning counts.
        """
        async with perf_timer() as timer:
            try:
                async with self._bot.api.content() as content:
                    report = await content.sync()
            except ContentError as e:
                LOG.exception("Admin-triggered content resync failed.")
                return OperationResult(
                    ok         = False,
                    title      = "Content Resync",
                    lines      = [f"Failed: `{e}`"],
                    elapsed_ms = timer.elapsed_ms,
                )

        # Committed, not failure-free. The content tree carries per-entity
        # failures that production startup logs and continues past — a run
        # that wrote 4,280 cards and skipped nine series is a partial
        # success, and colouring it as a failure would teach an admin to
        # ignore the colour. The count is on the report either way.
        return OperationResult(
            ok         = report.committed,
            title      = "Content Resync",
            lines      = self._sync_lines(report),
            elapsed_ms = timer.elapsed_ms,
        )

    def _sync_lines(self, report: SyncReport) -> list[str]:
        """Render a sync report as one line per scope, plus its totals."""
        lines = [
            f"**{scope.value.title()}:** `{stats}`"
            for scope, stats in report.stats.items()
            if stats.seen
        ]

        lines.append(
            f"**Committed:** `{report.committed}`"
            + ("  ·  **dry run**" if report.dry_run else "")
        )
        if report.failures:
            lines.append(f"**Failures:** `{len(report.failures)}`")
        if report.warnings:
            lines.append(f"**Warnings:** `{len(report.warnings)}`")

        lines.append("-# Rebuild the catalog to serve the new rows in-bot.")
        return lines

    # ── Catalog ───────────────────────────────────────────────────────────────

    async def rebuild_catalog(self) -> OperationResult:
        """
        Rebuild the catalog from the database, and the pools from it,
        then report the new catalog.

        Returns
        -------
        `OperationResult`
            The new catalog's counts, size and build time.
        """
        api = self._bot.api

        async with perf_timer() as timer:
            try:
                store = await api.rebuild_catalog()
            except (CatalogBuildError, PoolError) as e:
                LOG.exception("Admin-triggered catalog rebuild failed.")
                return OperationResult(
                    ok         = False,
                    title      = "Catalog Rebuild",
                    lines      = [
                        f"Failed: `{e}`",
                        "-# The previous catalog and pools are still serving.",
                    ],
                    elapsed_ms = timer.elapsed_ms,
                )

        pools = api.pools

        LOG.warning(
            "Catalog and pools rebuilt by an admin: %d card(s), "
            "%d pool(s).",
            len(store.cards),
            pools.pool_count,
        )
        return OperationResult(
            ok         = True,
            title      = "Catalog Rebuild",
            lines      = [
                f"**Cards:** `{len(store.cards):,}`  ·  "
                f"**Prints:** `{len(store.prints):,}`",
                f"**Size:** `{self._size(store.size_mb)}`  ·  "
                f"**Built in:** `{store.build_ms:.0f}ms`",
                f"**Pools rebuilt:** `{pools.pool_count}`",
            ],
            elapsed_ms = timer.elapsed_ms,
        )

    # ── Pools ─────────────────────────────────────────────────────────────────

    async def rebuild_pools(self) -> OperationResult:
        """
        Rebuild every pool against the catalog currently in memory, and
        report what each now holds.

        Returns
        -------
        `OperationResult`
            Each pool and how many drawable prints it now holds.
        """
        api = self._bot.api

        async with perf_timer() as timer:
            try:
                pools = api.rebuild_pools()
            except PoolError as e:
                LOG.exception("Admin-triggered pool rebuild failed.")
                return OperationResult(
                    ok         = False,
                    title      = "Pool Rebuild",
                    lines      = [
                        f"Failed: `{e}`",
                        "-# The previous pools are still serving.",
                    ],
                    elapsed_ms = timer.elapsed_ms,
                )

        LOG.warning("Pools rebuilt by an admin — %d pool(s).", pools.pool_count)
        return OperationResult(
            ok         = True,
            title      = "Pool Rebuild",
            lines      = [
                f"**{pool_id}:** `{pools.get_pool(pool_id).print_count:,}` prints"
                for pool_id in pools.pool_ids
            ] or ["No pools are configured."],
            elapsed_ms = timer.elapsed_ms,
        )

    # ── Extensions ────────────────────────────────────────────────────────────

    async def reload_extension(self, name: str, /) -> OperationResult:
        """
        Reload one extension's module tree in place.

        Delegates to `Bot.reload_extension`, which unloads and reloads
        atomically: a setup that raises halfway leaves the previous module
        state loaded rather than the bot with no cog. Reverting by hand
        would mean reimplementing that rollback against discord.py's own
        module bookkeeping.

        Unlike the enabled switch, this does pick up edited code. It does
        not pick up edited config: the YAML is read once at startup, and
        the reloaded `setup(bot)` reads the same already-parsed section.

        Parameters
        ----------
        name : `str`
            The extension name, as the controls panel lists it.

        Returns
        -------
        `OperationResult`
            Whether the reload took, and the module path it ran against.
        """
        path  = f"bot.cogs.{name}"
        title = f"Reload — {name}"

        if path not in self._bot.extensions:
            return OperationResult(
                ok    = False,
                title = title,
                lines = [f"`{path}` is not loaded."],
            )

        async with perf_timer() as timer:
            try:
                await self._bot.reload_extension(path)
            except ExtensionError as e:
                LOG.exception("Admin-triggered reload of %r failed.", name)
                return OperationResult(
                    ok         = False,
                    title      = title,
                    lines      = [
                        f"Failed: `{e}`",
                        "-# Rolled back. The previous version is still "
                        "loaded.",
                    ],
                    elapsed_ms = timer.elapsed_ms,
                )

        LOG.warning("Extension %r reloaded by an admin.", name)
        return OperationResult(
            ok         = True,
            title      = title,
            lines      = [
                f"**Module:** `{path}`",
                "-# Commands were not re-synced. A changed signature needs "
                "a sync to reach Discord.",
            ],
            elapsed_ms = timer.elapsed_ms,
        )

    # ── Icons ─────────────────────────────────────────────────────────────────

    async def rebuild_icons(self) -> OperationResult:
        """
        Reload every icon live: the free-text catalog and every
        registered enum domain.

        Unlike a catalog or pool rebuild this reloads the same
        `IconRegistry`
        instance rather than swapping in a new one: an extension's own
        icon domains were registered once, from its `setup(bot)`, and a
        fresh instance would have no way to learn about them again.

        Returns
        -------
        `OperationResult`
            Total icons loaded, plus Case A (placeholder) and Case B
            (missing) counts per domain.
        """
        async with perf_timer() as timer:
            try:
                await self._bot.icons.load()
            except IconError as e:
                LOG.exception("Admin-triggered icon reload failed.")
                return OperationResult(
                    ok         = False,
                    title      = "Icon Reload",
                    lines      = [
                        f"Failed: `{e}`",
                        "-# The previous icons are still serving.",
                    ],
                    elapsed_ms = timer.elapsed_ms,
                )

        icons    = self._bot.icons
        coverage = icons.coverage

        LOG.warning(
            "Icons reloaded by an admin — %d icon(s), %d placeholder(s), "
            "%d missing.",
            icons.total, coverage.placeholder_count, coverage.missing_count,
        )
        return OperationResult(
            ok         = True,
            title      = "Icon Reload",
            lines      = self._coverage_lines(icons.total, coverage),
            elapsed_ms = timer.elapsed_ms,
        )

    @staticmethod
    def _coverage_lines(total: int, coverage: IconCoverage) -> list[str]:
        """Render total icon count plus per-domain Case A/B tallies."""
        lines = [f"**Icons:** `{total:,}`"]

        for enum_cls, members in coverage.placeholders.items():
            lines.append(
                f"**{enum_cls.__name__} placeholder(s):** "
                f"`{', '.join(m.name for m in members)}`"
            )
        for enum_cls, members in coverage.missing.items():
            lines.append(
                f"**{enum_cls.__name__} missing:** "
                f"`{', '.join(m.name for m in members)}`"
            )

        if not coverage.placeholders and not coverage.missing:
            lines.append("-# Every exhaustive domain is fully covered.")

        return lines

    async def pool_report(self, pool_id: str, /) -> OperationResult:
        """
        Render one pool's sets and prints tables as attachments.

        Parameters
        ----------
        pool_id : `str`
            The pool to report on.

        Returns
        -------
        `OperationResult`
            Row counts, with both tables attached as text files.
        """
        async with perf_timer() as timer:
            try:
                report = self._bot.pools.generate_report(pool_id)
            except PoolError as e:
                return OperationResult(
                    ok         = False,
                    title      = f"Pool Report — {pool_id}",
                    lines      = [f"Failed: `{e}`"],
                    elapsed_ms = timer.elapsed_ms,
                )

        return OperationResult(
            ok         = True,
            title      = f"Pool Report — {pool_id}",
            lines      = [
                f"**Sets:** `{report.set_count:,}` rows",
                f"**Prints:** `{report.print_count:,}` rows",
            ],
            files      = [
                self._attachment(report.sets, f"{pool_id}_sets.txt"),
                self._attachment(report.prints, f"{pool_id}_prints.txt"),
            ],
            elapsed_ms = timer.elapsed_ms,
        )

    @staticmethod
    def _attachment(body: str, filename: str) -> File:
        """Wrap rendered report text as a sendable text file."""
        return File(BytesIO(body.encode("utf-8")), filename=filename)

    # ── Internals ─────────────────────────────────────────────────────────────

    @staticmethod
    def _size(size_mb: float | None) -> str:
        """Render a measured catalog size, or say it was not measured."""
        return "not measured" if size_mb is None else f"{size_mb:.1f}MB"
