from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from api.accounts import PurgeReport

if TYPE_CHECKING:
    from typing import (
        AsyncContextManager,
        Callable,
    )
    from lib.types import PlayerID
    from api.accounts import (
        AutoPurgeConfig,
        AccountService,
    )

    type AccountsProvider = Callable[[], AsyncContextManager[AccountService]]


__all__ = (
    "AccountRetentionJob",
)


LOG = logging.getLogger(__name__)


class AccountRetentionJob:
    """
    Permanently purges soft-deleted accounts once their retention
    window has passed.

    Each account is purged in its own session, so a failure rolls back
    only that account and the sweep carries on.

    Parameters
    ----------
    accounts : `AccountsProvider`
        Opens an `AccountService`.
    config : `AutoPurgeConfig`
        The retention policy and the sweep's own bounds.
    """

    def __init__(
        self,
        accounts: AccountsProvider,
        config:   AutoPurgeConfig,
    ) -> None:
        self._accounts = accounts
        self._config   = config

    # ── The Job ───────────────────────────────────────────────────────────────

    async def run(self) -> None:
        """
        Purge every account whose retention window has passed, up to
        `batch_size` per sweep.

        Logs one summary line, or nothing when there was no work.
        """
        self._log_report(await self.sweep())

    # ── Sweep ─────────────────────────────────────────────────────────────────

    async def sweep(self) -> PurgeReport:
        """
        Run one retention sweep and report what it did.

        Returns
        -------
        `PurgeReport`
            What the sweep found and what it purged. A dry run reports
            what it would have purged and purges nothing.
        """
        eligible, batch = await self._find_eligible()

        report = PurgeReport(
            eligible  = eligible,
            attempted = len(batch),
            dry_run   = self._config.dry_run,
        )

        if not batch or self._config.dry_run:
            return report

        await self._purge_batch(batch, report)
        return report

    async def _find_eligible(self) -> tuple[int, list[PlayerID]]:
        """
        Count every purge-eligible account and take this sweep's batch
        from the front of them.

        Returns
        -------
        `tuple[int, list[PlayerID]]`
            The total eligible, and the IDs this sweep will attempt.
        """
        retention = self._config.retention_days

        async with self._accounts() as service:
            eligible = await service.count_purge_eligible(retention)
            if not eligible:
                return 0, []
            batch = await service.get_purge_eligible(
                retention, limit=self._config.batch_size
            )

        return eligible, batch

    async def _purge_batch(
        self,
        player_ids: list[PlayerID],
        report:     PurgeReport,
    ) -> None:
        """
        Purge each account in its own session, updating `report` in
        place.

        Stops early and marks the report abandoned once `max_failures`
        is reached, where one is set.
        """
        for player_id in player_ids:
            try:
                async with self._accounts() as service:
                    await service.purge(player_id)
            except Exception:
                LOG.exception(
                    "Auto-purge: failed to purge player %s — skipping.",
                    player_id,
                )
                report.failed.append(player_id)

                if self._exhausted(report):
                    report.abandoned = True
                    LOG.error(
                        "Auto-purge: abandoning sweep after %d failure(s) — "
                        "%d account(s) left untried this run.",
                        report.failure_count,
                        report.attempted - report.purged - report.failure_count,
                    )
                    return
            else:
                report.purged += 1

    def _exhausted(self, report: PurgeReport) -> bool:
        """Whether the sweep has hit `max_failures`, where one is set."""
        cap = self._config.max_failures
        return cap is not None and report.failure_count >= cap

    # ── Reporting ─────────────────────────────────────────────────────────────

    def _log_report(self, report: PurgeReport) -> None:
        """Log one line summarising a sweep, or nothing if it had no work."""
        if report.is_empty:
            return

        if report.dry_run:
            LOG.info(
                "[DRY RUN] Auto-purge: would purge %d of %d "
                "retention-expired account(s).",
                report.attempted,
                report.eligible,
            )
            return

        if report.is_clean:
            LOG.info(
                "Auto-purge: purged %d account(s), %d still eligible.",
                report.purged,
                report.remaining,
            )
            return

        LOG.warning(
            "Auto-purge: purged %d of %d attempted, %d failed%s — "
            "%d still eligible. Failed IDs: %s",
            report.purged,
            report.attempted,
            report.failure_count,
            " (sweep abandoned)" if report.abandoned else "",
            report.remaining,
            report.failed,
        )
