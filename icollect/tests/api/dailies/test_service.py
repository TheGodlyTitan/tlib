from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    timedelta,
    date,
)

import pytest

from zoneinfo import ZoneInfo

from api.accounts import AccountService
from api.dailies import (
    AlreadyClaimedError,
    DailyService,
    DailyError,
)
from database.repositories import (
    PaymentHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    DailyRepository,
    CopyRepository,
)
from database.repositories import SettingRepository
from lib.enums import (
    PaymentType,
    CopySource,
    Currency,
    Setting,
)

from .conftest import (
    FIRST_MILESTONE_COIN,
    FIRST_MILESTONE_AT,
    LAST_MILESTONE_AT,
    POOL_ID,
    BASE_COIN,
    TIER_COIN,
    BASE_XP,
    TIER_AT,
    TODAY,
    build_config,
)

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
    )
    from database.types import AsyncSession
    from api.dailies import DailiesAPIConfig


type SetDay = Callable[[date], None]
type MakeService = Callable[..., DailyService]


YESTERDAY = TODAY - timedelta(days=1)

LADDERLESS = build_config(milestones={})
"""The suite's figures with no milestones, for a case about the streak.

A seeded claim yesterday is also the month's second, which the default
milestone at two would collect. Dropping the ladder leaves the tier as
the only thing stacking on the base reward.
"""


# ── The First Claim ───────────────────────────────────────────────────────────

async def test_a_first_claim_pays_the_base_reward(
    service: DailyService,
    player:  int,
) -> None:
    result = await service.claim(player)

    assert result.xp        == BASE_XP
    assert result.earnings  == {Currency.COIN: BASE_COIN}
    assert result.streak    == 1
    assert result.milestone is None
    assert result.cards     == ()


async def test_a_first_claim_credits_the_balance_it_reports(
    service:  DailyService,
    player:   int,
    balances: BalanceRepository,
) -> None:
    before = await balances.get_balance(player, Currency.COIN)

    result = await service.claim(player)

    after = await balances.get_balance(player, Currency.COIN)
    assert after == before + BASE_COIN
    assert result.balances == {Currency.COIN: after}


async def test_a_first_claim_writes_the_row_for_today(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    await service.claim(player)

    claim = await dailies.get_latest(player)
    assert claim is not None
    assert claim.claimed_on == TODAY
    assert claim.streak     == 1


async def test_a_claim_logs_one_payment_per_currency_credited(
    service:            DailyService,
    player:             int,
    session:            AsyncSession,
    flush_transactions: Callable[[], Awaitable[int]],
) -> None:
    await service.claim(player)
    await flush_transactions()

    history = PaymentHistoryRepository(session)
    entries = await history.get_history(
        player_id = player,
        type      = PaymentType.DAILY_REWARD,
    )

    assert len(entries) == 1
    assert entries[0].currency  is Currency.COIN
    assert entries[0].amount    == BASE_COIN
    assert entries[0].reference == TODAY.isoformat()


# ── The Second Press ──────────────────────────────────────────────────────────

async def test_a_second_claim_on_the_same_day_is_refused(
    service: DailyService,
    player:  int,
) -> None:
    await service.claim(player)

    with pytest.raises(AlreadyClaimedError) as refusal:
        await service.claim(player)

    assert refusal.value.on == TODAY


async def test_a_refused_second_claim_pays_nothing(
    service:  DailyService,
    player:   int,
    balances: BalanceRepository,
) -> None:
    await service.claim(player)
    paid = await balances.get_balance(player, Currency.COIN)

    with pytest.raises(AlreadyClaimedError):
        await service.claim(player)

    assert await balances.get_balance(player, Currency.COIN) == paid


# ── The Streak ────────────────────────────────────────────────────────────────

async def test_a_claim_the_day_after_the_last_one_continues_the_run(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    await dailies.record_claim(player, on=YESTERDAY, streak=1)

    result = await service.claim(player)

    assert result.streak == 2


async def test_a_claim_after_a_missed_day_starts_the_run_again(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    # Two days back rather than one: a missed day resets to 1, with no
    # grace day, which is the rule a player can state without being
    # told it.
    await dailies.record_claim(player, on=TODAY - timedelta(days=2), streak=9)

    result = await service.claim(player)

    assert result.streak == 1


async def test_a_run_reaching_the_tier_is_paid_for_it(
    make_service: MakeService,
    player:       int,
    dailies:      DailyRepository,
) -> None:
    await dailies.record_claim(player, on=YESTERDAY, streak=TIER_AT - 1)

    result = await make_service(LADDERLESS).claim(player)

    assert result.streak   == TIER_AT
    assert result.earnings == {Currency.COIN: BASE_COIN + TIER_COIN}


async def test_a_run_past_the_tier_is_still_paid_for_it(
    make_service: MakeService,
    player:       int,
    dailies:      DailyRepository,
) -> None:
    await dailies.record_claim(player, on=YESTERDAY, streak=TIER_AT + 20)

    result = await make_service(LADDERLESS).claim(player)

    assert result.earnings == {Currency.COIN: BASE_COIN + TIER_COIN}


async def test_a_run_continues_across_a_month_boundary(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
    clock:   SetDay,
) -> None:
    clock(date(2026, 4, 1))
    await dailies.record_claim(player, on=date(2026, 3, 31), streak=4)

    result = await service.claim(player)

    assert result.streak == 5


# ── Milestones ────────────────────────────────────────────────────────────────

async def test_the_claim_landing_on_a_milestone_is_paid_for_it(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    await dailies.record_claim(player, on=YESTERDAY, streak=1)

    result = await service.claim(player)

    assert result.board.month_claims == FIRST_MILESTONE_AT
    assert result.milestone          == FIRST_MILESTONE_AT
    assert result.earnings[Currency.COIN] == (
        BASE_COIN + TIER_COIN * 0 + FIRST_MILESTONE_COIN
    )


async def test_the_claim_after_a_milestone_does_not_collect_it_again(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
    clock:   SetDay,
) -> None:
    # Three claims in the month, so the count passes the milestone at
    # two rather than landing on it.
    await dailies.record_claim(player, on=TODAY - timedelta(days=2), streak=1)
    await dailies.record_claim(player, on=YESTERDAY, streak=2)

    result = await service.claim(player)

    assert result.board.month_claims == FIRST_MILESTONE_AT + 1
    assert result.milestone is None


async def test_the_same_count_in_the_next_month_collects_it_again(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
    clock:   SetDay,
) -> None:
    # The monthly reset is arithmetic rather than a job: April's count
    # starts at zero because March's rows fall outside the span.
    for day in range(1, 11):
        await dailies.record_claim(player, on=date(2026, 3, day), streak=day)

    clock(date(2026, 4, 2))
    await dailies.record_claim(player, on=date(2026, 4, 1), streak=11)

    result = await service.claim(player)

    assert result.board.month_claims == FIRST_MILESTONE_AT
    assert result.milestone          == FIRST_MILESTONE_AT


# ── Cards ─────────────────────────────────────────────────────────────────────

async def test_a_card_reward_issues_a_copy_the_player_owns(
    make_service: MakeService,
    player:       int,
    copies:       CopyRepository,
) -> None:
    config = build_config(reward={
        "xp":    BASE_XP,
        "cards": {"pool": POOL_ID, "count": 1},
    })

    result = await make_service(config).claim(player)

    assert len(result.cards) == 1

    granted = result.cards[0]
    assert granted.copy.source  is CopySource.REWARDED
    assert granted.copy.print_sequence == 1
    assert granted.tag
    assert granted.card.name    == "Pidgey"

    held = await copies.get_by_player(player)
    assert [copy.id for copy in held] == [granted.copy.id]


async def test_a_card_count_above_one_issues_that_many_copies(
    make_service: MakeService,
    player:       int,
) -> None:
    config = build_config(reward={
        "xp":    BASE_XP,
        "cards": {"pool": POOL_ID, "count": 3},
    })

    result = await make_service(config).claim(player)

    sequences = [card.copy.print_sequence for card in result.cards]
    assert sequences == [1, 2, 3]


# ── A Non-Active Account ──────────────────────────────────────────────────────

async def test_an_unregistered_id_gets_an_empty_board(
    service: DailyService,
) -> None:
    board = await service.load(404)

    assert board.today         == TODAY
    assert board.registered_on == TODAY
    assert board.claimed_days  == frozenset()
    assert board.streak        == 0
    assert board.total         == 0
    assert board.month_claims  == 0
    assert not board.claimed_today


async def test_a_banned_player_gets_an_empty_board(
    service:  DailyService,
    player:   int,
    accounts: AccountService,
    dailies:  DailyRepository,
) -> None:
    await dailies.record_claim(player, on=YESTERDAY, streak=4)
    await accounts.ban(player, reason="testing", banned_by=1)

    board = await service.load(player)

    assert board.total        == 0
    assert board.claimed_days == frozenset()


async def test_an_unregistered_id_cannot_claim(
    service: DailyService,
) -> None:
    with pytest.raises(DailyError):
        await service.claim(404)


# ── The Board ─────────────────────────────────────────────────────────────────

async def test_a_board_before_the_first_claim_claims_nothing(
    service: DailyService,
    player:  int,
) -> None:
    board = await service.load(player)

    assert board.claimed_days == frozenset()
    assert board.streak       == 0
    assert board.total        == 0
    assert not board.claimed_today


async def test_a_board_reads_the_registration_day_off_the_player_row(
    service: DailyService,
    player:  int,
    players: PlayerRepository,
) -> None:
    # The row's own timestamp rather than the frozen clock: the server
    # default writes it, so this is the one field on the board the
    # suite cannot choose.
    row = await players.get(player)
    assert row is not None

    board = await service.load(player)

    assert board.registered_on == row.registered_at.date()


async def test_a_board_lists_the_days_claimed_this_month(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    await dailies.record_claim(player, on=date(2026, 2, 28), streak=1)
    await dailies.record_claim(player, on=date(2026, 3, 1), streak=2)
    await dailies.record_claim(player, on=date(2026, 3, 31), streak=1)
    await dailies.record_claim(player, on=date(2026, 4, 1), streak=2)

    board = await service.load(player)

    assert board.claimed_days == frozenset({
        date(2026, 3, 1),
        date(2026, 3, 31),
    })
    assert board.month_claims == 2
    assert board.total        == 4


async def test_a_board_reports_a_live_run_from_yesterdays_claim(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    await dailies.record_claim(player, on=YESTERDAY, streak=6)

    board = await service.load(player)

    assert board.streak == 6
    assert not board.claimed_today


async def test_a_board_reports_no_run_once_a_day_is_missed(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    # The stored number is still 6, and showing it would advertise a
    # run the next claim resets to 1.
    await dailies.record_claim(player, on=TODAY - timedelta(days=2), streak=6)

    board = await service.load(player)

    assert board.streak == 0


async def test_a_board_keeps_the_longest_run_after_the_current_one_resets(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    # The same missed day as above: the live run is gone and the record
    # is not, which is the pair the board renders.
    await dailies.record_claim(player, on=TODAY - timedelta(days=2), streak=6)

    board = await service.load(player)

    assert board.streak         == 0
    assert board.longest_streak == 6


async def test_a_claim_that_sets_a_record_reports_it_on_the_board(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    # The read is after the insert, so the claim that beat the old
    # record is counted rather than the one it beat.
    await dailies.record_claim(player, on=YESTERDAY, streak=3)

    result = await service.claim(player)

    assert result.streak               == 4
    assert result.board.longest_streak == 4


async def test_a_claim_today_leaves_the_board_claimed(
    service: DailyService,
    player:  int,
) -> None:
    await service.claim(player)

    board = await service.load(player)

    assert board.claimed_today
    assert board.streak == 1
    assert board.total  == 1


async def test_a_board_carries_the_thresholds_without_their_rewards(
    service: DailyService,
    player:  int,
) -> None:
    board = await service.load(player)

    assert board.milestones     == (FIRST_MILESTONE_AT, LAST_MILESTONE_AT)
    assert board.next_milestone == FIRST_MILESTONE_AT


async def test_the_next_milestone_moves_up_as_the_month_fills(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    for day in range(1, FIRST_MILESTONE_AT + 1):
        await dailies.record_claim(player, on=date(2026, 3, day), streak=day)

    board = await service.load(player)

    assert board.next_milestone == LAST_MILESTONE_AT


async def test_the_next_milestone_is_gone_once_every_one_is_behind(
    service: DailyService,
    player:  int,
    dailies: DailyRepository,
) -> None:
    for day in range(1, LAST_MILESTONE_AT + 2):
        await dailies.record_claim(player, on=date(2026, 3, day), streak=day)

    board = await service.load(player)

    assert board.next_milestone is None


async def test_the_board_a_claim_returns_already_counts_it(
    service: DailyService,
    player:  int,
) -> None:
    result = await service.claim(player)

    assert result.board.claimed_today
    assert result.board.claimed_days == frozenset({TODAY})
    assert result.board.total        == 1
    assert result.board.streak       == 1


# ── A Failed Claim ────────────────────────────────────────────────────────────

async def test_a_claim_that_fails_mid_grant_leaves_no_row_and_no_credit(
    make_service: MakeService,
    player:       int,
    session:      AsyncSession,
    balances:     BalanceRepository,
    dailies:      DailyRepository,
) -> None:
    # The pool is named in config and resolved at grant time, so a
    # config naming one the manager does not hold fails after the row
    # and the credit are written. `get_service` is what rolls that
    # back in production; the rollback here stands in for it.
    config = build_config(reward={
        "xp":    BASE_XP,
        "cards": {"pool": "nosuchpool", "count": 1},
    })
    before = await balances.get_balance(player, Currency.COIN)

    with pytest.raises(KeyError):
        await make_service(config).claim(player)

    await session.rollback()

    assert await dailies.get_latest(player) is None
    assert await balances.get_balance(player, Currency.COIN) == before


# ── The Player's Zone ─────────────────────────────────────────────────────────

# Noon UTC on `TODAY` is 01:00 the next day in Auckland (+13 in March)
# and 02:00 the same day in Honolulu (-10). One frozen instant, two
# calendars twenty-three hours apart, which is what makes a zone case
# assertable without moving the clock.
TOMORROW = TODAY + timedelta(days=1)


async def set_zone(
    settings: SettingRepository,
    player:   int,
    zone:     ZoneInfo,
) -> None:
    """Put a player in one zone, as `/settings` would."""
    await settings.set_setting(player, Setting.ACCOUNT_TIMEZONE, zone)


async def test_a_claim_is_dated_in_the_players_own_zone(
    service:  DailyService,
    player:   int,
    settings: SettingRepository,
    dailies:  DailyRepository,
) -> None:
    await set_zone(settings, player, ZoneInfo("Pacific/Auckland"))

    await service.claim(player)

    claim = await dailies.get_latest(player)
    assert claim is not None
    assert claim.claimed_on == TOMORROW


async def test_a_player_who_set_no_zone_is_dated_in_utc(
    service:  DailyService,
    player:   int,
    dailies:  DailyRepository,
) -> None:
    # The setting's default, reached without a row, which is what every
    # account registered before the setting existed holds.
    await service.claim(player)

    claim = await dailies.get_latest(player)
    assert claim is not None
    assert claim.claimed_on == TODAY


async def test_a_board_is_dated_in_the_players_own_zone(
    service:  DailyService,
    player:   int,
    settings: SettingRepository,
) -> None:
    await set_zone(settings, player, ZoneInfo("Pacific/Auckland"))

    board = await service.load(player)

    assert board.today    == TOMORROW
    assert board.timezone is ZoneInfo("Pacific/Auckland")


async def test_a_board_carries_the_zone_its_day_was_read_in(
    service:  DailyService,
    player:   int,
    settings: SettingRepository,
) -> None:
    # The screen renders the next reset off this, so a board carrying
    # the wrong zone would count down to a midnight its own calendar
    # disagrees with.
    await set_zone(settings, player, ZoneInfo("America/New_York"))

    board = await service.load(player)

    assert board.timezone is ZoneInfo("America/New_York")


async def test_a_claim_in_another_zone_still_counts_toward_the_month(
    service:  DailyService,
    player:   int,
    settings: SettingRepository,
) -> None:
    await set_zone(settings, player, ZoneInfo("Pacific/Auckland"))

    result = await service.claim(player)

    assert result.board.month_claims == 1
    assert result.board.claimed_days == {TOMORROW}


async def test_moving_the_zone_west_cannot_claim_a_second_time(
    service:  DailyService,
    player:   int,
    settings: SettingRepository,
    dailies:  DailyRepository,
) -> None:
    """
    A westward move is refused rather than paid.

    Claiming from Auckland writes a row dated tomorrow in UTC terms.
    Moving to Honolulu puts the player on the day before that, so the
    primary key does not collide and the insert would succeed: the
    `==` check this replaced would have paid the reward twice and
    reset the streak to 1 doing it.
    """
    await set_zone(settings, player, ZoneInfo("Pacific/Auckland"))
    await service.claim(player)

    await set_zone(settings, player, ZoneInfo("Pacific/Honolulu"))

    with pytest.raises(AlreadyClaimedError):
        await service.claim(player)

    assert await dailies.count_for(player) == 1


async def test_a_refused_westward_claim_names_the_day_already_held(
    service:  DailyService,
    player:   int,
    settings: SettingRepository,
) -> None:
    # The day the row holds rather than the day the player is on: it is
    # the one that explains the refusal, and the two differ only in
    # this case.
    await set_zone(settings, player, ZoneInfo("Pacific/Auckland"))
    await service.claim(player)

    await set_zone(settings, player, ZoneInfo("Pacific/Honolulu"))

    with pytest.raises(AlreadyClaimedError) as raised:
        await service.claim(player)

    assert raised.value.on == TOMORROW


async def test_moving_the_zone_east_brings_one_claim_forward(
    service:  DailyService,
    player:   int,
    settings: SettingRepository,
    dailies:  DailyRepository,
) -> None:
    """
    An eastward move is allowed, and gains exactly one claim.

    The accepted half of the trade. Honolulu is on `TODAY` and Auckland
    is already on the next day, so a player who claims and then moves
    east claims again hours later on a continued streak. Going back
    west is what the refusal above blocks and there are only
    twenty-three hours of east to travel, so the gain stops at one — a
    cheaper bound than a 24-hour gap rule, which would also refuse a
    player claiming at 09:00 one morning and 08:00 the next.
    """
    await set_zone(settings, player, ZoneInfo("Pacific/Honolulu"))
    await service.claim(player)

    await set_zone(settings, player, ZoneInfo("Pacific/Auckland"))
    second = await service.claim(player)

    assert second.streak == 2
    assert await dailies.count_for(player) == 2

    # And then it stops: there is no zone left that is a further day
    # ahead, so the next press is refused until the calendar moves.
    with pytest.raises(AlreadyClaimedError):
        await service.claim(player)
