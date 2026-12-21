from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    timedelta,
    UTC,
)
import logging

import pytest

from database.repositories import PlayerRepository

from tests.fakes import FakeAPI

from api.maintenance import AccountRetentionJob
from api.accounts import PurgeReport

from tests.database.factories import build_player
from tests.database.helpers import persist

from tests.bot.cogs.accounts.conftest import build_api_config

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.accounts import AccountService


def _deleted_at(days_ago: int) -> datetime:
    """A naive UTC timestamp `days_ago` in the past."""
    return datetime.now(UTC).replace(tzinfo=None) - timedelta(days=days_ago)


# ── Fixtures ──────────────────────────────────────────────────────────────────

def make_job(
    session: AsyncSession,
    **purge_overrides,
) -> AccountRetentionJob:
    """
    Build an `AccountRetentionJob` over the test's own session.

    Nothing starts a loop: a job is a plain object, and `JobRunner` is
    what puts one on a clock. Every test here drives `sweep` or `run`
    directly, which is why both are public.
    """
    retention = build_api_config(auto_purge=purge_overrides)
    api       = FakeAPI(session, config=None)
    return AccountRetentionJob(api.accounts, retention.auto_purge)


@pytest.fixture
def job(session: AsyncSession) -> AccountRetentionJob:
    """A job with a 7-day window, no cap and no failure limit."""
    return make_job(session)


async def expired(session: AsyncSession, count: int = 1, days: int = 30) -> list[int]:
    """
    Persist `count` soft-deleted players outside the retention window.
    """
    ids = []
    for _ in range(count):
        row = build_player(deleted_at=_deleted_at(days))
        await persist(session, row)
        ids.append(row.id)
    return ids


# ── Empty Sweep ───────────────────────────────────────────────────────────────

async def test_a_sweep_with_nothing_to_do_reports_empty(
    job: AccountRetentionJob,
) -> None:
    report = await job.sweep()

    assert report.is_empty is True
    assert report.eligible == 0
    assert report.purged == 0


async def test_an_empty_sweep_logs_nothing(
    job: AccountRetentionJob,
    caplog,
) -> None:
    # A job running every few hours for the life of the process should not
    # be the loudest thing in the log.
    with caplog.at_level(logging.INFO, logger="api.maintenance.jobs.account_retention"):
        job._log_report(await job.sweep())

    assert caplog.records == []


async def test_an_account_inside_the_window_is_not_swept(
    job: AccountRetentionJob,
    session: AsyncSession,
) -> None:
    await persist(session, build_player(deleted_at=_deleted_at(1)))

    assert (await job.sweep()).eligible == 0


async def test_an_active_account_is_never_swept(
    job: AccountRetentionJob,
    session: AsyncSession,
) -> None:
    await persist(session, build_player())

    assert (await job.sweep()).eligible == 0


# ── Purging ───────────────────────────────────────────────────────────────────

async def test_a_sweep_purges_an_expired_account(
    job: AccountRetentionJob,
    session: AsyncSession,
) -> None:
    [player_id] = await expired(session)

    report = await job.sweep()

    assert report.purged == 1
    assert await PlayerRepository(session).get_deleted(player_id) is None


async def test_a_sweep_purges_every_expired_account(
    job: AccountRetentionJob,
    session: AsyncSession,
) -> None:
    await expired(session, count=3)

    report = await job.sweep()

    assert (report.eligible, report.attempted, report.purged) == (3, 3, 3)
    assert report.is_clean is True


async def test_a_sweep_leaves_accounts_inside_the_window(
    job: AccountRetentionJob,
    session: AsyncSession,
) -> None:
    await expired(session)
    recent = build_player(deleted_at=_deleted_at(1))
    await persist(session, recent)

    await job.sweep()

    assert await PlayerRepository(session).get_deleted(recent.id) is not None


async def test_a_sweep_leaves_active_accounts(
    job: AccountRetentionJob,
    session: AsyncSession,
) -> None:
    active = build_player()
    await persist(session, active)
    await expired(session)

    await job.sweep()

    assert await PlayerRepository(session).exists(active.id) is True


# ── Batching ──────────────────────────────────────────────────────────────────

async def test_batch_size_caps_what_a_sweep_attempts(
    session: AsyncSession,
) -> None:
    job = make_job(session, batch_size=2)
    await expired(session, count=5)

    report = await job.sweep()

    assert report.attempted == 2
    assert report.purged == 2


async def test_a_capped_sweep_still_reports_the_full_total(
    session: AsyncSession,
) -> None:
    # The figure that says whether batch_size is keeping up with
    # interval_hours.
    job = make_job(session, batch_size=2)
    await expired(session, count=5)

    report = await job.sweep()

    assert report.eligible == 5
    assert report.remaining == 3


async def test_consecutive_sweeps_clear_the_backlog(
    session: AsyncSession,
) -> None:
    job = make_job(session, batch_size=2)
    await expired(session, count=5)

    for _ in range(3):
        await job.sweep()

    assert (await job.sweep()).eligible == 0


# ── Dry Run ───────────────────────────────────────────────────────────────────

async def test_a_dry_run_purges_nothing(
    session: AsyncSession,
) -> None:
    job = make_job(session, dry_run=True)
    [player_id] = await expired(session)

    report = await job.sweep()

    assert report.purged == 0
    assert await PlayerRepository(session).get_deleted(player_id) is not None


async def test_a_dry_run_reports_what_it_would_have_done(
    session: AsyncSession,
) -> None:
    # `purged` being zero means nothing without `dry_run`.
    job = make_job(session, dry_run=True)
    await expired(session, count=3)

    report = await job.sweep()

    assert report.dry_run is True
    assert report.eligible == 3
    assert report.attempted == 3


async def test_a_dry_run_logs_what_it_would_have_done(
    session: AsyncSession,
    caplog,
) -> None:
    job = make_job(session, dry_run=True)
    await expired(session)

    with caplog.at_level(logging.INFO, logger="api.maintenance.jobs.account_retention"):
        job._log_report(await job.sweep())

    assert "DRY RUN" in caplog.text


# ── Failures ──────────────────────────────────────────────────────────────────

class _FailingService:
    """
    A service that raises on every purge, standing in for a database error
    mid-sweep.
    """

    def __init__(self, session, **kwargs) -> None:
        self._session = session

    async def count_purge_eligible(self, retention_days, /) -> int:
        return 3

    async def get_purge_eligible(self, retention_days, /, *, limit=None):
        return [1, 2, 3][:limit]

    async def purge(self, player_id, /) -> None:
        raise RuntimeError("database is on fire")


@pytest.fixture
def failing_job(session: AsyncSession) -> AccountRetentionJob:
    """
    A job whose every purge raises, with no failure cap.

    Replaces the provider rather than a method on the job: the job
    holds one bound `accounts` provider and nothing else, so that is
    the seam a failure is injected at.
    """
    job = make_job(session)
    job._accounts = _failing_provider(session)
    return job


def _failing_provider(session):
    """Return an `accounts` provider yielding a service that cannot purge."""
    import contextlib

    @contextlib.asynccontextmanager
    async def accounts():
        yield _FailingService(session)

    return accounts


async def test_a_failure_does_not_stop_the_sweep(
    failing_job: AccountRetentionJob,
) -> None:
    # One session per account, so a failure on one rolls back only that one
    # and the sweep carries on.
    report = await failing_job.sweep()

    assert report.failure_count == 3
    assert report.purged == 0


async def test_failures_are_recorded_as_ids(
    failing_job: AccountRetentionJob,
) -> None:
    # The whole point of continuing past a failure is being able to go back
    # to the specific accounts afterwards.
    report = await failing_job.sweep()

    assert report.failed == [1, 2, 3]


async def test_a_sweep_with_failures_is_not_clean(
    failing_job: AccountRetentionJob,
) -> None:
    assert (await failing_job.sweep()).is_clean is False


async def test_max_failures_abandons_the_sweep(
    session: AsyncSession,
) -> None:
    # A sweep that keeps failing is usually failing for one reason.
    job = make_job(session, max_failures=2)
    job._accounts = _failing_provider(session)

    report = await job.sweep()

    assert report.abandoned is True
    assert report.failure_count == 2


async def test_no_failure_cap_means_never_giving_up_early(
    failing_job: AccountRetentionJob,
) -> None:
    report = await failing_job.sweep()

    assert report.abandoned is False
    assert report.failure_count == 3


async def test_a_failed_sweep_logs_a_warning(
    failing_job: AccountRetentionJob,
    caplog,
) -> None:
    with caplog.at_level(
        logging.WARNING, logger="api.maintenance.jobs.account_retention"
    ):
        failing_job._log_report(await failing_job.sweep())

    assert "failed" in caplog.text


# ── Retention Independence ────────────────────────────────────────────────────

async def test_the_sweep_runs_even_with_the_module_switched_off(
    session: AsyncSession,
) -> None:
    # Retention is not a player-facing action: turning accounts off
    # must not quietly stop honouring deletion requests already made.
    # The policy is on `APIConfig.accounts`, which the extension's
    # master switch cannot reach at all.
    from bot.cogs.accounts import AccountsCogConfig

    assert "auto_purge" not in AccountsCogConfig.model_fields

    job = make_job(session)
    [player_id] = await expired(session)

    report = await job.sweep()

    assert report.purged == 1
    assert await PlayerRepository(session).get_deleted(player_id) is None


# ── Report ────────────────────────────────────────────────────────────────────

def test_an_untouched_report_is_empty_and_clean() -> None:
    report = PurgeReport()

    assert report.is_empty is True
    assert report.is_clean is True
    assert report.failure_count == 0


def test_remaining_counts_what_the_next_sweep_inherits() -> None:
    report = PurgeReport(eligible=10, attempted=4, purged=3, failed=[9])

    assert report.remaining == 7


def test_a_report_with_failures_is_not_clean() -> None:
    assert PurgeReport(eligible=1, failed=[1]).is_clean is False


def test_an_abandoned_report_is_not_clean() -> None:
    assert PurgeReport(eligible=1, abandoned=True).is_clean is False
