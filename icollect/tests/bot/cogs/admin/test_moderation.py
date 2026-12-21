"""
Moderation actions, against real repositories.

Account lifecycle is `AccountService`'s and tested there; what these pin is
what this service adds on top — that an action reports what it did rather
than raising, that a balance cannot be driven negative, and that an ID with
no account is refused instead of having state invented for it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from lib.enums import (
    PaymentType,
    Currency,
)
from database.repositories import (
    PaymentHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    LevelRepository,
    PityRepository,
)

from api.accounts import AccountStatus
from api.leveling import calculate_level
from api.moderation import ModerationService

if TYPE_CHECKING:
    from database.types import AsyncSession


PLAYER = 300_000_000_000_000_001
ADMIN  = 300_000_000_000_000_002
STRANGER = 300_000_000_000_000_003


@pytest.fixture
def service(session: AsyncSession) -> ModerationService:
    return ModerationService(session)


@pytest.fixture
async def registered(session: AsyncSession) -> int:
    """One registered player, created through the repository."""
    await PlayerRepository(session).register(PLAYER)
    return PLAYER


# ── Lookup ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_lookup_of_an_unknown_id_returns_a_record(
    service: ModerationService,
) -> None:
    """
    An ID that never registered is a legitimate answer, not an error — the
    inspector says so far better than an exception would.
    """
    record = await service.lookup(STRANGER)

    assert record.player_id == STRANGER
    assert record.status is AccountStatus.NONE
    assert record.exists is False
    assert record.xp == 0
    assert record.copies == 0
    assert record.registered_at is None


@pytest.mark.asyncio
async def test_lookup_of_a_registered_player(
    service: ModerationService,
    registered: int,
) -> None:
    record = await service.lookup(registered)

    assert record.status is AccountStatus.ACTIVE
    assert record.exists is True
    assert record.registered_at is not None


@pytest.mark.asyncio
async def test_lookup_sees_a_soft_deleted_account(
    service: ModerationService,
    registered: int,
) -> None:
    """
    The account an inspector is most often asked about. `get` applies the
    repository's visibility scope and cannot see it, so the service has to
    fall through to `get_deleted` — without that the record would read as
    if the ID had never registered.
    """
    await service.delete(registered, by=ADMIN)

    record = await service.lookup(registered)

    assert record.status is AccountStatus.DELETED
    assert record.exists is True
    assert record.deleted_at is not None


# ── Balances ──────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_credit_then_read_back(
    session: AsyncSession,
    service: ModerationService,
    registered: int,
) -> None:
    result = await service.adjust_balance(
        registered, currency=Currency.COIN, amount=500, by=ADMIN
    )

    assert result.ok is True
    assert await BalanceRepository(session).get_balance(
        registered, Currency.COIN
    ) == 500


@pytest.mark.asyncio
async def test_debit_clamps_at_zero_and_says_so(
    session: AsyncSession,
    service: ModerationService,
    registered: int,
) -> None:
    """
    A balance column that went negative would put the economy in a state
    no game rule can produce. The clamp is reported rather than silent, so
    an admin who meant to take 900 knows only 100 was there.
    """
    await service.adjust_balance(
        registered, currency=Currency.COIN, amount=100, by=ADMIN
    )

    result = await service.adjust_balance(
        registered, currency=Currency.COIN, amount=-900, by=ADMIN
    )

    assert result.ok is True
    assert "Clamped at zero" in (result.detail or "")
    assert await BalanceRepository(session).get_balance(
        registered, Currency.COIN
    ) == 0


@pytest.mark.asyncio
async def test_zero_adjustment_is_refused(
    service: ModerationService,
    registered: int,
) -> None:
    result = await service.adjust_balance(
        registered, currency=Currency.COIN, amount=0, by=ADMIN
    )

    assert result.ok is False


@pytest.mark.asyncio
async def test_balance_on_an_unknown_id_is_refused(
    session: AsyncSession,
    service: ModerationService,
) -> None:
    """
    Crediting a player who does not exist would create a balance row that
    outlives nothing and reads as a phantom holder in the circulation
    totals on the analytics panel.
    """
    result = await service.adjust_balance(
        STRANGER, currency=Currency.COIN, amount=500, by=ADMIN
    )

    assert result.ok is False
    assert await BalanceRepository(session).get_balance(
        STRANGER, Currency.COIN
    ) == 0


@pytest.mark.asyncio
async def test_a_soft_deleted_account_can_still_be_adjusted(
    service: ModerationService,
    registered: int,
) -> None:
    """
    The row still exists and is restorable, so correcting a balance before
    a restore has to work — the guard is on the row, not on the status.
    """
    await service.delete(registered, by=ADMIN)

    result = await service.adjust_balance(
        registered, currency=Currency.COIN, amount=50, by=ADMIN
    )

    assert result.ok is True


async def test_an_adjustment_is_logged_against_the_acting_admin(
    session:    AsyncSession,
    service:    ModerationService,
    registered: int,
) -> None:
    await service.adjust_balance(
        registered, currency=Currency.COIN, amount=500, by=ADMIN
    )

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = registered,
    )

    assert len(entries) == 1
    assert entries[0].type            is PaymentType.ADMIN_ADJUSTMENT
    assert entries[0].amount          == 500
    assert entries[0].balance         == 500
    assert entries[0].counterparty_id == ADMIN


async def test_a_clamped_debit_logs_the_delta_that_landed(
    session:    AsyncSession,
    service:    ModerationService,
    registered: int,
) -> None:
    """
    The log records what moved, not what was asked for.

    An admin taking 900 from a balance of 100 moves 100, and a row
    saying -900 against a resulting balance of 0 would be a pair of
    figures the log cannot reconcile — the one thing recording the
    balance was meant to prevent.
    """
    await service.adjust_balance(
        registered, currency=Currency.COIN, amount=100, by=ADMIN
    )
    await service.adjust_balance(
        registered, currency=Currency.COIN, amount=-900, by=ADMIN
    )

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = registered,
    )

    assert entries[0].amount  == -100
    assert entries[0].balance == 0


async def test_an_adjustment_that_moves_nothing_logs_nothing(
    session:    AsyncSession,
    service:    ModerationService,
    registered: int,
) -> None:
    # A debit against an empty balance clamps to the balance it started
    # at, so nothing moved and there is nothing to record. Without the
    # guard this would be a zero row, which the check constraint rejects
    # and would take the whole adjustment down with it.
    result = await service.adjust_balance(
        registered, currency=Currency.COIN, amount=-500, by=ADMIN
    )

    assert result.ok is True
    assert await PaymentHistoryRepository(session).get_history() == []


async def test_a_refused_adjustment_logs_nothing(
    session: AsyncSession,
    service: ModerationService,
) -> None:
    await service.adjust_balance(
        STRANGER, currency=Currency.COIN, amount=500, by=ADMIN
    )

    assert await PaymentHistoryRepository(session).get_history() == []


# ── XP ────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_set_xp_sets_the_level_with_it(
    session: AsyncSession,
    service: ModerationService,
    registered: int,
) -> None:
    result = await service.set_xp(registered, amount=12_500, by=ADMIN)

    assert result.ok is True
    level = await LevelRepository(session).get_level(registered)
    assert level.total_xp == 12_500
    assert f"`{calculate_level(12_500)}`" in (result.detail or "")


@pytest.mark.asyncio
async def test_negative_xp_is_refused(
    service: ModerationService,
    registered: int,
) -> None:
    result = await service.set_xp(registered, amount=-1, by=ADMIN)

    assert result.ok is False


@pytest.mark.asyncio
async def test_xp_on_an_unknown_id_is_refused(
    service: ModerationService,
) -> None:
    assert (await service.set_xp(STRANGER, amount=10, by=ADMIN)).ok is False


# ── Pity ──────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_reset_pity_reports_what_it_was(
    session: AsyncSession,
    service: ModerationService,
    registered: int,
) -> None:
    pity = PityRepository(session)
    await pity.set_pity(registered, 7)

    result = await service.reset_pity(registered, by=ADMIN)

    assert result.ok is True
    assert "`7`" in result.summary
    assert await pity.get_pity(registered) == 0


# ── Bans ──────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_an_unregistered_id_can_be_banned(
    service: ModerationService,
) -> None:
    """
    A ban is recorded against the Discord ID, with no foreign key to
    `players` — which is what stops a purge from laundering one, and what
    makes banning a stranger meaningful.
    """
    result = await service.ban(STRANGER, reason="Self-botting", by=ADMIN)

    assert result.ok is True

    record = await service.lookup(STRANGER)
    assert record.status is AccountStatus.BANNED
    assert record.ban_reason == "Self-botting"
    assert record.banned_by == ADMIN
    assert record.exists is False


@pytest.mark.asyncio
async def test_rebanning_revises_the_reason(
    service: ModerationService,
) -> None:
    await service.ban(STRANGER, reason="First reason", by=ADMIN)
    await service.ban(STRANGER, reason="Better reason", by=ADMIN)

    assert (await service.lookup(STRANGER)).ban_reason == "Better reason"


@pytest.mark.asyncio
async def test_unbanning_an_unbanned_id_reports_no_effect(
    service: ModerationService,
) -> None:
    """
    Not an error. Reporting it as one would train an admin to retry an
    action that already has the outcome they wanted.
    """
    result = await service.unban(STRANGER, by=ADMIN)

    assert result.ok is False
    assert "not banned" in result.summary


@pytest.mark.asyncio
async def test_ban_survives_a_purge(
    service: ModerationService,
    registered: int,
) -> None:
    await service.ban(registered, reason="Cheating", by=ADMIN)
    purged = await service.purge(registered, by=ADMIN)

    assert purged.ok is True

    record = await service.lookup(registered)
    assert record.status is AccountStatus.BANNED
    assert record.ban_reason == "Cheating"
    assert record.exists is False


# ── Lifecycle Reporting ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_lifecycle_actions_on_an_unknown_id_are_refused(
    service: ModerationService,
) -> None:
    for action in (service.delete, service.restore, service.purge):
        result = await action(STRANGER, by=ADMIN)
        assert result.ok is False, action.__name__
        assert "No account" in result.summary


@pytest.mark.asyncio
async def test_delete_then_restore_round_trips(
    service: ModerationService,
    registered: int,
) -> None:
    assert (await service.delete(registered, by=ADMIN)).ok is True
    assert (await service.lookup(registered)).status is AccountStatus.DELETED

    assert (await service.restore(registered, by=ADMIN)).ok is True
    assert (await service.lookup(registered)).status is AccountStatus.ACTIVE
