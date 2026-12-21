from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    timedelta,
    UTC,
)

import pytest

from database.repositories import (
    PaymentHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    LevelRepository,
    PityRepository,
    BanRepository,
)
from lib.enums import (
    PaymentType,
    Currency,
)

from api.accounts import AccountStatus
from api.accounts.errors import (
    AlreadyRegisteredError,
    RestoreRequiredError,
    AccountBannedError,
    NotRegisteredError,
)

from tests.database.factories import build_player
from tests.database.helpers import persist

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.accounts import (
        AccountService,
        StatusCache,
    )


PLAYER_ID = 500_001
UNKNOWN_ID = 999_999_999


def _deleted_at(days_ago: int) -> datetime:
    """A naive UTC timestamp `days_ago` in the past."""
    return datetime.now(UTC).replace(tzinfo=None) - timedelta(days=days_ago)


# ── Status ────────────────────────────────────────────────────────────────────

async def test_status_is_none_for_an_unknown_id(
    service: AccountService,
) -> None:
    assert await service.get_status(UNKNOWN_ID) is AccountStatus.NONE


async def test_status_is_active_after_registering(
    service: AccountService,
) -> None:
    await service.register(PLAYER_ID, {})

    assert await service.get_status(PLAYER_ID) is AccountStatus.ACTIVE


async def test_status_is_deleted_after_unregistering(
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)

    assert await service.get_status(registered) is AccountStatus.DELETED


async def test_status_is_none_again_after_a_purge(
    service: AccountService,
    registered: int,
) -> None:
    await service.purge(registered)

    assert await service.get_status(registered) is AccountStatus.NONE


async def test_status_is_banned_for_a_banned_registered_player(
    service: AccountService,
    registered: int,
) -> None:
    # A ban outranks the player row, which is the whole reason BANNED is a
    # status rather than a separate flag.
    await service.ban(registered, reason="cheating", banned_by=1)

    assert await service.get_status(registered) is AccountStatus.BANNED


async def test_status_is_banned_for_an_id_that_never_registered(
    service: AccountService,
) -> None:
    # A pre-emptive ban, only expressible because `banned_players` has no
    # foreign key to `players`.
    await service.ban(UNKNOWN_ID, reason="pre-emptive", banned_by=1)

    assert await service.get_status(UNKNOWN_ID) is AccountStatus.BANNED


async def test_status_is_banned_for_a_deleted_player(
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)
    await service.ban(registered, reason="cheating", banned_by=1)

    assert await service.get_status(registered) is AccountStatus.BANNED


async def test_status_returns_to_the_player_row_after_an_unban(
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)
    await service.unban(registered)

    assert await service.get_status(registered) is AccountStatus.ACTIVE


# ── Is Registered ─────────────────────────────────────────────────────────────

async def test_is_registered_is_true_only_for_active(
    service: AccountService,
    registered: int,
) -> None:
    assert await service.is_registered(registered) is True


async def test_is_registered_is_false_for_a_deleted_account(
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)

    assert await service.is_registered(registered) is False


async def test_is_registered_is_false_for_a_banned_player(
    service: AccountService,
    registered: int,
) -> None:
    # "Can this player do the thing", not "does a row exist".
    await service.ban(registered, reason="cheating", banned_by=1)

    assert await service.is_registered(registered) is False


# ── Register ──────────────────────────────────────────────────────────────────

async def test_register_returns_the_player(
    service: AccountService,
) -> None:
    player = await service.register(PLAYER_ID, {})

    assert player.id == PLAYER_ID
    assert player.deleted_at is None


async def test_register_grants_the_starting_balances(
    service: AccountService,
    session: AsyncSession,
) -> None:
    await service.register(PLAYER_ID, {Currency.COIN: 100, Currency.GOLD: 5})

    balances = await BalanceRepository(session).get_balances(PLAYER_ID)
    assert balances[Currency.COIN] == 100
    assert balances[Currency.GOLD] == 5


async def test_register_creates_only_the_granted_balance_rows(
    service: AccountService,
    session: AsyncSession,
) -> None:
    # The lazy-row change: nine currencies, two rows.
    await service.register(PLAYER_ID, {Currency.COIN: 100, Currency.GOLD: 5})

    assert await BalanceRepository(session).count_for(PLAYER_ID) == 2


async def test_register_with_no_balances_creates_no_rows(
    service: AccountService,
    session: AsyncSession,
) -> None:
    await service.register(PLAYER_ID, {})

    assert await BalanceRepository(session).count_for(PLAYER_ID) == 0


async def test_register_logs_each_starting_balance_it_granted(
    service: AccountService,
    session: AsyncSession,
) -> None:
    await service.register(PLAYER_ID, {Currency.COIN: 100, Currency.GOLD: 5})

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = PLAYER_ID,
    )
    logged = {(entry.currency, entry.amount, entry.balance) for entry in entries}

    assert logged == {
        (Currency.COIN, 100, 100),
        (Currency.GOLD, 5, 5),
    }
    assert {entry.type for entry in entries} == {PaymentType.REGISTRATION}


async def test_register_with_no_balances_logs_no_payment(
    service: AccountService,
    session: AsyncSession,
) -> None:
    # No row was written, so there is no movement to record. A log entry
    # here would claim a balance changed when none was created.
    await service.register(PLAYER_ID, {})

    assert await PaymentHistoryRepository(session).get_history() == []


async def test_register_accepts_no_balances_argument_at_all(
    service: AccountService,
) -> None:
    player = await service.register(PLAYER_ID)

    assert player.id == PLAYER_ID


async def test_register_creates_the_level_and_pity_records(
    service: AccountService,
    session: AsyncSession,
) -> None:
    # Both are read on essentially every turn, so unlike balances they are
    # written up front.
    await service.register(PLAYER_ID, {})

    assert await LevelRepository(session).get_level(PLAYER_ID) is not None
    assert await PityRepository(session).get_counter(PLAYER_ID) is not None


async def test_register_refuses_an_active_account(
    service: AccountService,
    registered: int,
) -> None:
    with pytest.raises(AlreadyRegisteredError):
        await service.register(registered, {})


async def test_register_refuses_a_deleted_account(
    service: AccountService,
    registered: int,
) -> None:
    # Registering again would silently abandon everything they owned —
    # restore is the way back.
    await service.unregister(registered)

    with pytest.raises(RestoreRequiredError):
        await service.register(registered, {})


async def test_register_refuses_a_banned_id(
    service: AccountService,
) -> None:
    # Checked in the service, not only in the command check, so a ban
    # issued in between still stops the registration.
    await service.ban(UNKNOWN_ID, reason="pre-emptive", banned_by=1)

    with pytest.raises(AccountBannedError):
        await service.register(UNKNOWN_ID, {})


async def test_a_ban_refusal_carries_the_reason(
    service: AccountService,
    registered: int,
) -> None:
    # `AccountBannedEmbed` renders the reason, so every refusal that can
    # know it has to carry it.
    await service.ban(registered, reason="cheating", banned_by=1)

    with pytest.raises(AccountBannedError) as raised:
        await service.unregister(registered)

    assert raised.value.reason == "cheating"


# ── Restore ───────────────────────────────────────────────────────────────────

async def test_restore_reactivates_the_account(
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)

    player = await service.restore(registered)

    assert player.deleted_at is None
    assert await service.get_status(registered) is AccountStatus.ACTIVE


async def test_restore_preserves_the_players_balances(
    service: AccountService,
    session: AsyncSession,
) -> None:
    # The point of a soft delete: nothing was removed, so nothing has to be
    # rebuilt.
    await service.register(PLAYER_ID, {Currency.COIN: 250})
    await service.unregister(PLAYER_ID)

    await service.restore(PLAYER_ID)

    balances = await BalanceRepository(session).get_balances(PLAYER_ID)
    assert balances[Currency.COIN] == 250


async def test_restore_refuses_an_unknown_id(
    service: AccountService,
) -> None:
    with pytest.raises(NotRegisteredError):
        await service.restore(UNKNOWN_ID)


async def test_restore_refuses_an_active_account(
    service: AccountService,
    registered: int,
) -> None:
    with pytest.raises(AlreadyRegisteredError):
        await service.restore(registered)


async def test_restore_refuses_a_banned_id(
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)
    await service.ban(registered, reason="cheating", banned_by=1)

    with pytest.raises(AccountBannedError):
        await service.restore(registered)


async def test_restore_works_past_the_retention_window(
    service: AccountService,
    session: AsyncSession,
) -> None:
    # Deliberate: an account stays restorable until the sweep physically
    # removes it. The advertised deadline is the sweep's schedule, not a
    # check made here.
    row = build_player(deleted_at=_deleted_at(30))
    await persist(session, row)

    player = await service.restore(row.id)

    assert player.deleted_at is None


# ── Unregister ────────────────────────────────────────────────────────────────

async def test_unregister_soft_deletes_the_account(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    player = await service.unregister(registered)

    assert player.deleted_at is not None
    assert await PlayerRepository(session).get(registered) is None
    assert await PlayerRepository(session).get_deleted(registered) is not None


async def test_unregister_keeps_the_players_state(
    service: AccountService,
    session: AsyncSession,
) -> None:
    await service.register(PLAYER_ID, {Currency.COIN: 100})

    await service.unregister(PLAYER_ID)

    assert await BalanceRepository(session).count_for(PLAYER_ID) == 1
    assert await LevelRepository(session).get_level(PLAYER_ID) is not None


async def test_unregister_refuses_an_unknown_id(
    service: AccountService,
) -> None:
    with pytest.raises(NotRegisteredError):
        await service.unregister(UNKNOWN_ID)


async def test_unregister_refuses_an_already_deleted_account(
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)

    with pytest.raises(RestoreRequiredError):
        await service.unregister(registered)


async def test_unregister_refuses_a_banned_id(
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)

    with pytest.raises(AccountBannedError):
        await service.unregister(registered)


# ── Purge ─────────────────────────────────────────────────────────────────────

async def test_purge_removes_a_deleted_account(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    # The retention sweep's path.
    await service.unregister(registered)

    await service.purge(registered)

    assert await PlayerRepository(session).get_deleted(registered) is None


async def test_purge_removes_an_active_account(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    # purge_mode's path: it deletes outright without a soft-delete first, so
    # refusing an ACTIVE account here would make purge_mode unimplementable.
    await service.purge(registered)

    assert await PlayerRepository(session).get(registered) is None


async def test_purge_cascades_the_players_state(
    service: AccountService,
    session: AsyncSession,
) -> None:
    await service.register(PLAYER_ID, {Currency.COIN: 100})

    await service.purge(PLAYER_ID)

    assert await BalanceRepository(session).count_for(PLAYER_ID) == 0
    assert await LevelRepository(session).get_level(PLAYER_ID) is None
    assert await PityRepository(session).get_counter(PLAYER_ID) is None


async def test_purge_refuses_an_unknown_id(
    service: AccountService,
) -> None:
    with pytest.raises(NotRegisteredError):
        await service.purge(UNKNOWN_ID)


async def test_purge_refuses_a_banned_id_with_no_account(
    service: AccountService,
) -> None:
    # BANNED says nothing about whether a player row exists, so purge has
    # to look — and there is nothing here to purge.
    await service.ban(UNKNOWN_ID, reason="pre-emptive", banned_by=1)

    with pytest.raises(NotRegisteredError):
        await service.purge(UNKNOWN_ID)


async def test_purge_removes_a_banned_players_account(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)

    await service.purge(registered)

    assert await PlayerRepository(session).get(registered) is None


async def test_a_purge_does_not_launder_a_ban(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    # The reason banned_players carries no foreign key: re-registering
    # under the same Discord ID must not get round a ban.
    await service.ban(registered, reason="cheating", banned_by=1)
    await service.purge(registered)

    assert await BanRepository(session).is_banned(registered) is True
    assert await service.get_status(registered) is AccountStatus.BANNED

    with pytest.raises(AccountBannedError):
        await service.register(registered, {})


# ── Retention ─────────────────────────────────────────────────────────────────

async def test_purge_eligible_finds_expired_accounts(
    service: AccountService,
    session: AsyncSession,
) -> None:
    expired = build_player(deleted_at=_deleted_at(30))
    await persist(session, expired)

    assert await service.get_purge_eligible(7) == [expired.id]


async def test_purge_eligible_excludes_accounts_inside_the_window(
    service: AccountService,
    session: AsyncSession,
) -> None:
    await persist(session, build_player(deleted_at=_deleted_at(1)))

    assert await service.get_purge_eligible(7) == []


async def test_purge_eligible_excludes_active_accounts(
    service: AccountService,
    registered: int,
) -> None:
    assert await service.get_purge_eligible(7) == []


async def test_purge_eligible_respects_the_limit(
    service: AccountService,
    session: AsyncSession,
) -> None:
    for _ in range(3):
        await persist(session, build_player(deleted_at=_deleted_at(30)))

    assert len(await service.get_purge_eligible(7, limit=2)) == 2


async def test_count_purge_eligible_is_uncapped(
    service: AccountService,
    session: AsyncSession,
) -> None:
    # What lets a capped sweep say how much is left.
    for _ in range(3):
        await persist(session, build_player(deleted_at=_deleted_at(30)))

    assert await service.count_purge_eligible(7) == 3


async def test_count_purge_eligible_is_zero_when_nothing_expired(
    service: AccountService,
    registered: int,
) -> None:
    assert await service.count_purge_eligible(7) == 0


# ── Moderation ────────────────────────────────────────────────────────────────

async def test_ban_records_the_reason_and_the_admin(
    service: AccountService,
    registered: int,
) -> None:
    ban = await service.ban(registered, reason="cheating", banned_by=77)

    assert ban.reason == "cheating"
    assert ban.banned_by == 77


async def test_ban_does_not_delete_the_account(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    # A banned player's collection stays intact and untouchable, so
    # lifting the ban restores access rather than requiring a rebuild.
    await service.ban(registered, reason="cheating", banned_by=1)

    assert await PlayerRepository(session).get(registered) is not None


async def test_ban_can_be_revised(
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="first", banned_by=1)

    ban = await service.ban(registered, reason="second", banned_by=2)

    assert ban.reason == "second"


async def test_unban_reports_whether_a_ban_was_lifted(
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)

    assert await service.unban(registered) is True
    assert await service.unban(registered) is False


async def test_get_ban_returns_the_record(
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)

    ban = await service.get_ban(registered)

    assert ban is not None
    assert ban.reason == "cheating"


async def test_get_ban_is_none_for_an_unbanned_id(
    service: AccountService,
    registered: int,
) -> None:
    assert await service.get_ban(registered) is None


# ── Administration ────────────────────────────────────────────────────────────

async def test_force_delete_soft_deletes_without_a_status_guard(
    service: AccountService,
    registered: int,
) -> None:
    player = await service.force_delete(registered)

    assert player is not None
    assert player.deleted_at is not None


async def test_force_delete_reports_a_missing_account(
    service: AccountService,
) -> None:
    # Reports rather than refuses, so an admin command can say "no such
    # player" without catching an error.
    assert await service.force_delete(UNKNOWN_ID) is None


async def test_force_delete_works_on_a_banned_player(
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)

    assert await service.force_delete(registered) is not None


async def test_force_restore_reactivates_an_account(
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)

    player = await service.force_restore(registered)

    assert player is not None
    assert player.deleted_at is None


async def test_force_restore_reports_a_missing_account(
    service: AccountService,
) -> None:
    assert await service.force_restore(UNKNOWN_ID) is None


async def test_force_purge_removes_the_account(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    assert await service.force_purge(registered) is True
    assert await PlayerRepository(session).get(registered) is None


async def test_force_purge_reports_a_missing_account(
    service: AccountService,
) -> None:
    assert await service.force_purge(UNKNOWN_ID) is False


async def test_force_purge_removes_a_deleted_account(
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    await service.unregister(registered)

    assert await service.force_purge(registered) is True
    assert await PlayerRepository(session).get_deleted(registered) is None


# ── Scoping ───────────────────────────────────────────────────────────────────

async def test_a_transition_leaves_other_accounts_alone(
    service: AccountService,
    registered: int,
    other_player,
) -> None:
    await service.purge(registered)

    assert await service.get_status(other_player.id) is AccountStatus.ACTIVE


async def test_a_ban_is_scoped_to_one_id(
    service: AccountService,
    registered: int,
    other_player,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)

    assert await service.get_status(other_player.id) is AccountStatus.ACTIVE


# ── Caching ───────────────────────────────────────────────────────────────────

async def test_the_service_caches_a_resolved_status(
    cached_service: AccountService,
    cache: StatusCache,
    registered: int,
) -> None:
    await cached_service.get_status(registered)

    assert cache.get(registered) is AccountStatus.ACTIVE


@pytest.mark.parametrize(
    "transition",
    ["unregister", "purge", "force_delete", "force_purge"],
)
async def test_every_transition_invalidates_the_cache(
    cached_service: AccountService,
    cache: StatusCache,
    registered: int,
    transition: str,
) -> None:
    # The rule the whole cache rests on. A transition that forgot to
    # invalidate would leave the player ACTIVE for a full TTL.
    await cached_service.get_status(registered)
    assert cache.get(registered) is AccountStatus.ACTIVE

    await getattr(cached_service, transition)(registered)

    assert cache.get(registered) is None


async def test_register_invalidates_the_cache(
    cached_service: AccountService,
    cache: StatusCache,
) -> None:
    # A NONE cached by the check that let /start through must not survive
    # the registration.
    await cached_service.get_status(PLAYER_ID)
    assert cache.get(PLAYER_ID) is AccountStatus.NONE

    await cached_service.register(PLAYER_ID, {})

    assert cache.get(PLAYER_ID) is None


async def test_restore_invalidates_the_cache(
    cached_service: AccountService,
    cache: StatusCache,
    registered: int,
) -> None:
    await cached_service.unregister(registered)
    await cached_service.get_status(registered)

    await cached_service.restore(registered)

    assert cache.get(registered) is None


async def test_banning_invalidates_the_cache(
    cached_service: AccountService,
    cache: StatusCache,
    registered: int,
) -> None:
    # Why ban lives on the account service rather than being reached
    # through BanRepository: a ban issued around the cache would stay
    # invisible for a TTL.
    await cached_service.get_status(registered)
    assert cache.get(registered) is AccountStatus.ACTIVE

    await cached_service.ban(registered, reason="cheating", banned_by=1)

    assert cache.get(registered) is None
    assert await cached_service.get_status(registered) is AccountStatus.BANNED


async def test_unbanning_invalidates_the_cache(
    cached_service: AccountService,
    cache: StatusCache,
    registered: int,
) -> None:
    await cached_service.ban(registered, reason="cheating", banned_by=1)
    await cached_service.get_status(registered)

    await cached_service.unban(registered)

    assert cache.get(registered) is None
    assert await cached_service.get_status(registered) is AccountStatus.ACTIVE


async def test_a_service_with_no_cache_always_reads_through(
    service: AccountService,
    registered: int,
) -> None:
    # The default is a disabled cache, so a test — or any caller that does
    # not opt in — cannot be misled by a stale entry.
    await service.get_status(registered)
    await service.force_delete(registered)

    assert await service.get_status(registered) is AccountStatus.DELETED
