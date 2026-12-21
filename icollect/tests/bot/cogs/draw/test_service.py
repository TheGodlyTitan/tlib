from __future__ import annotations

from zoneinfo import ZoneInfo
from typing import TYPE_CHECKING
from random import Random
from datetime import (
    datetime,
    timedelta,
    UTC,
)

import pytest

from database.repositories import (
    PaymentHistoryRepository,
    DrawHistoryRepository,
    BalanceRepository,
    SettingRepository,
    LevelRepository,
    PityRepository,
    CopyRepository,
    StatRepository,
)

from lib.enums import (
    AchievementStat,
    NotifyTarget,
    PaymentType,
    CopySource,
    Currency,
    Setting,
)

from api.draw import service as service_module
from api.draw import (
    DrawService,
    DrawBuffer,
)
from api.draw import (
    DrawPoolInconsistencyError,
    DrawPoolUnavailable,
    CopyNotDiscardable,
)

from .conftest import (
    build_leveling_config,
    config_kwargs,
    build_config,
)

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Callable
    from database.types import AsyncSession


# ── Committing ────────────────────────────────────────────────────────────────

async def test_a_draw_issues_a_copy(
    service: DrawService,
    session: AsyncSession,
    player,
) -> None:
    result = await service.draw(player.id)

    copies = await CopyRepository(session).get_by_player(player.id)
    assert [copy.id for copy in copies] == [result.copy.id]


async def test_the_copy_is_owned_by_the_drawing_player(
    service: DrawService,
    player,
) -> None:
    result = await service.draw(player.id)

    assert result.copy.player_id == player.id
    assert result.copy.originator_id == player.id


async def test_the_copy_records_the_draw_as_its_source(
    service: DrawService,
    player,
) -> None:
    result = await service.draw(player.id)

    assert result.copy.source is CopySource.DRAWN


async def test_the_copy_matches_the_rolled_print(
    service: DrawService,
    player,
) -> None:
    result = await service.draw(player.id)

    assert result.copy.print_id == result.print.id
    assert result.copy.card_id == result.card.id


async def test_the_copy_gets_a_tag_and_a_sequence(
    service: DrawService,
    player,
) -> None:
    # `issue` claims both; a draw must not be producing bare inserts.
    result = await service.draw(player.id)

    assert result.copy.tag
    assert result.copy.print_sequence == 1


async def test_consecutive_draws_advance_the_print_sequence(
    service: DrawService,
    make_pools,
    make_service,
    player,
) -> None:
    # One print in the pool, so both draws hit it.

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    first  = await service.draw(player.id)
    second = await service.draw(player.id)

    assert (first.copy.print_sequence, second.copy.print_sequence) == (1, 2)


# ── History ───────────────────────────────────────────────────────────────────

async def test_a_draw_is_logged(
    service:     DrawService,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    result = await service.draw(player.id)
    await flush_draws()

    entries = await DrawHistoryRepository(session).get_history(player_id=player.id)
    assert len(entries) == 1
    assert entries[0].copy_id == result.copy.id


async def test_the_log_records_the_roll_odds(
    service:     DrawService,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    # Not recoverable after the fact — a pool rebuild changes what the same
    # print would roll at, so this is the only chance to record it.
    result = await service.draw(player.id)
    await flush_draws()

    entry = (await DrawHistoryRepository(session).get_history(player_id=player.id))[0]
    assert entry.odds == pytest.approx(result.odds)


async def test_the_log_records_whether_pity_fired(
    service:     DrawService,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    await service.draw(player.id)
    await flush_draws()

    entry = (await DrawHistoryRepository(session).get_history(player_id=player.id))[0]
    assert entry.was_pity is False


async def test_the_log_records_the_pool(
    service:     DrawService,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    result = await service.draw(player.id)
    await flush_draws()

    entry = (await DrawHistoryRepository(session).get_history(player_id=player.id))[0]
    assert entry.pool_id == result.pool_id == "drawpool"


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_owned_count_includes_the_draw_just_made(
    make_pools,
    make_service,
    player,
) -> None:
    # The new-card bonus and the "new" badge both key on this being 1 for a
    # first copy, which means it has to be read *after* the issue.

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    first  = await service.draw(player.id)
    second = await service.draw(player.id)

    assert (first.owned_count, second.owned_count) == (1, 2)


async def test_total_drawn_counts_from_the_log(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    # Counted from history rather than owned copies, so a copy that is later
    # deleted still counts. Deleting one and re-reading proves which source
    # is being used.

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    first = await service.draw(player.id)
    await CopyRepository(session).soft_delete(first.copy.id)

    second = await service.draw(player.id)

    assert second.total_drawn == 2
    assert second.owned_count == 1


async def test_is_new_card_tracks_ownership_not_draws(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    # A player who drew a card and traded it away is not seeing it for the
    # first time — but they do own one copy again, so the badge is correct.

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    first = await service.draw(player.id)
    assert first.is_new_card is True

    await CopyRepository(session).soft_delete(first.copy.id)
    second = await service.draw(player.id)

    assert second.is_new_card is True
    assert second.total_drawn == 2


# ── Rewards ───────────────────────────────────────────────────────────────────

async def test_a_draw_credits_xp(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    result = await service.draw(player.id)

    assert result.xp == 1  # tcg_common, fixed at 1 in the test config
    assert await LevelRepository(session).get_xp(player.id) == 1


async def test_a_draw_credits_currency(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    result = await service.draw(player.id)

    assert result.earnings[Currency.COIN] == 2
    assert await BalanceRepository(session).get_balance(player.id, Currency.COIN) == 2


async def test_a_draw_logs_the_currency_it_paid(
    flush_transactions: Callable,
    make_pools,
    make_service,
    session:            AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    result = await service.draw(player.id)
    await flush_transactions()
    entries = await PaymentHistoryRepository(session).get_history(
        player_id = player.id,
    )

    assert len(entries) == 1
    assert entries[0].type     is PaymentType.DRAW_REWARD
    assert entries[0].currency is Currency.COIN
    assert entries[0].amount   == 2
    assert entries[0].balance  == 2
    assert entries[0].reference == result.print.id


async def test_a_draw_that_pays_nothing_logs_nothing(
    flush_transactions: Callable,
    make_pools,
    make_service,
    session:            AsyncSession,
    player,
) -> None:
    """
    A rarity with no reward entry writes no payment row.

    The log says a balance moved, so a draw that moved none has nothing
    to record. `add_balances` skips a non-positive amount, and the loop
    over its result is what inherits that — a loop over `earnings`
    instead would write a zero row and trip the check constraint.
    """
    service = make_service(
        pools   = make_pools({"core-1": 1.0}),
        pity    = {"enabled": False},
        rewards = {"rarity_rewards": {}, "variant_multipliers": [],
                   "variant_rewards": [], "bonus_rewards": {}},
    )

    await service.draw(player.id)

    assert await flush_transactions() == 0
    assert await PaymentHistoryRepository(session).get_history() == []


async def test_the_logged_balance_is_the_running_total(
    flush_transactions: Callable,
    make_pools,
    make_service,
    session:            AsyncSession,
    player,
) -> None:
    # Each row records the balance *after* its own credit, so two draws
    # read 2 then 4 rather than 2 twice.
    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    await service.draw(player.id)
    await service.draw(player.id)
    await flush_transactions()

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = player.id,
    )

    assert [entry.balance for entry in entries] == [4, 2]


async def test_a_refused_draw_logs_no_payment(
    flush_transactions: Callable,
    empty_pools,
    make_service,
    session:            AsyncSession,
    player,
) -> None:
    service = make_service(pools=empty_pools, pity={"enabled": False})

    with pytest.raises(DrawPoolUnavailable):
        await service.draw(player.id)

    assert await flush_transactions() == 0
    assert await PaymentHistoryRepository(session).get_history() == []


async def test_the_result_reports_the_resulting_balance(
    make_pools,
    make_service,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    await service.draw(player.id)
    second = await service.draw(player.id)

    assert second.new_balances[Currency.COIN] == 4


async def test_a_variant_multiplier_scales_the_base_reward(
    make_pools,
    make_service,
    player,
) -> None:
    # holo-4a is a Holofoil at x2.0 on a rare holo base of 10xp / 20 coin.

    service = make_service(pools=make_pools({"holo-4a": 1.0}), pity={"enabled": False})

    result = await service.draw(player.id)

    assert result.xp == 20
    assert result.earnings[Currency.COIN] == 40


async def test_a_variant_reward_is_added_unscaled(
    make_pools,
    make_service,
    player,
) -> None:
    # The flat 5 shinedust is granted for the variant, after the multiplier —
    # scaling it by the same multiplier would compound two ideas of "special".

    service = make_service(pools=make_pools({"holo-4a": 1.0}), pity={"enabled": False})

    result = await service.draw(player.id)

    assert result.earnings[Currency.SHINEDUST] == 5


async def test_a_rarity_with_no_reward_entry_pays_nothing(
    make_pools,
    make_service,
    player,
) -> None:

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"rarity_rewards": {}, "variant_multipliers": [],
                 "variant_rewards": [], "bonus_rewards": {}},
    )

    result = await service.draw(player.id)

    assert result.xp == 0
    assert result.earnings == {}


async def test_a_paying_draw_still_happens_when_nothing_is_owed(
    make_pools,
    make_service,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    # A zero payout must not skip the copy or the log.

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"rarity_rewards": {}, "variant_multipliers": [],
                 "variant_rewards": [], "bonus_rewards": {}},
    )

    result = await service.draw(player.id)
    await flush_draws()

    assert result.copy is not None
    assert len(await DrawHistoryRepository(session).get_history(player_id=player.id)) == 1


# ── Bonuses ───────────────────────────────────────────────────────────────────

async def test_the_new_card_bonus_fires_on_a_first_copy(
    make_pools,
    make_service,
    player,
) -> None:

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"bonus_rewards": {"new_card": {"xp": 100, "currencies": {}}}},
    )

    result = await service.draw(player.id)

    assert "new_card" in result.bonuses
    assert result.xp == 101  # 1 base + 100 bonus


async def test_the_new_card_bonus_does_not_fire_on_a_duplicate(
    make_pools,
    make_service,
    player,
) -> None:

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"bonus_rewards": {"new_card": {"xp": 100, "currencies": {}}}},
    )

    await service.draw(player.id)
    second = await service.draw(player.id)

    assert "new_card" not in second.bonuses


async def test_the_daily_bonus_fires_on_a_first_ever_draw(
    make_pools,
    make_service,
    player,
) -> None:

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"bonus_rewards": {"daily_draw": {"xp": 50, "currencies": {}}}},
    )

    result = await service.draw(player.id)

    assert "daily_draw" in result.bonuses


async def test_the_daily_bonus_does_not_fire_twice_in_a_day(
    make_pools,
    make_service,
    player,
) -> None:
    # The regression this guards: the entry for *this* draw is written before
    # the check runs, so a naive "newest entry is today" read makes every
    # draw the first of the day.

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"bonus_rewards": {"daily_draw": {"xp": 50, "currencies": {}}}},
    )

    await service.draw(player.id)
    second = await service.draw(player.id)

    assert "daily_draw" not in second.bonuses


async def test_the_daily_bonus_fires_again_the_next_day(
    make_pools,
    make_service,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"bonus_rewards": {"daily_draw": {"xp": 50, "currencies": {}}}},
    )

    await service.draw(player.id)
    await flush_draws()

    # Age the only prior draw into yesterday. Written first, because a
    # buffered entry is frozen and the check reads the buffer first.
    entries = await DrawHistoryRepository(session).get_history(player_id=player.id)
    entries[0].drawn_at = datetime.now(UTC) - timedelta(days=1)
    await session.flush()

    second = await service.draw(player.id)

    assert "daily_draw" in second.bonuses


async def test_the_draw_count_bonus_fires_on_the_nth_draw(
    make_pools,
    make_service,
    player,
) -> None:

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"bonus_rewards": {
            "draw_count": {"every": 3, "xp": 30, "currencies": {}}
        }},
    )

    fired = [
        "draw_count" in (await service.draw(player.id)).bonuses
        for _ in range(4)
    ]

    assert fired == [False, False, True, False]


async def test_the_draw_count_bonus_does_not_fire_on_a_first_draw(
    make_pools,
    make_service,
    player,
) -> None:
    # A zero-based count would satisfy `0 % every` and pay the milestone
    # immediately, which is the guard in `_triggered`.

    service = make_service(
        pools=make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        rewards={"bonus_rewards": {
            "draw_count": {"every": 100, "xp": 30, "currencies": {}}
        }},
    )

    result = await service.draw(player.id)

    assert "draw_count" not in result.bonuses


# ── Pity ──────────────────────────────────────────────────────────────────────

async def test_a_counting_rarity_advances_the_streak(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    # tcg_common counts in the test config.
    service = make_service(pools=make_pools({"core-1": 1.0}, pity={"holo-4": 1.0}))

    await service.draw(player.id)

    assert await PityRepository(session).get_pity(player.id) == 1


async def test_a_non_counting_rarity_resets_the_streak(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    # core-3 is tcg_rare, which does not count.
    service = make_service(pools=make_pools({"core-3": 1.0}, pity={"holo-4": 1.0}))

    await PityRepository(session).set_pity(player.id, 2)
    await service.draw(player.id)

    assert await PityRepository(session).get_pity(player.id) == 0


async def test_the_streak_selects_the_pity_pool_at_the_threshold(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}, pity={"holo-4": 1.0}))

    await PityRepository(session).set_pity(player.id, 3)
    result = await service.draw(player.id)

    assert result.was_pity is True
    assert result.pool_id == "pitypool"
    assert result.print.id == "holo-4"


async def test_a_streak_below_the_threshold_uses_the_standard_pool(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}, pity={"holo-4": 1.0}))

    await PityRepository(session).set_pity(player.id, 2)
    result = await service.draw(player.id)

    assert result.was_pity is False
    assert result.pool_id == "drawpool"


async def test_a_pity_draw_always_resets_the_streak(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    # Even though the pity pool here returns a *counting* rarity: the streak
    # existed to guarantee that draw, and it has.

    service = make_service(pools=make_pools({"core-1": 1.0}, pity={"core-1": 1.0}))

    await PityRepository(session).set_pity(player.id, 3)
    result = await service.draw(player.id)

    assert result.was_pity is True
    assert await PityRepository(session).get_pity(player.id) == 0


async def test_disabled_pity_never_touches_the_counter(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    await PityRepository(session).set_pity(player.id, 2)
    await service.draw(player.id)

    assert await PityRepository(session).get_pity(player.id) == 2


# ── Counters ──────────────────────────────────────────────────────────────────

async def test_a_draw_moves_the_total_counter(
    service: DrawService,
    session: AsyncSession,
    player,
) -> None:
    await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 1


async def test_ten_draws_move_the_total_counter_to_ten(
    service: DrawService,
    session: AsyncSession,
    player,
) -> None:
    for _ in range(10):
        await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 10


async def test_the_total_counter_matches_the_logged_draws(
    service:     DrawService,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    # The reconciliation check. A counter is a second statement of
    # something `draw_history` also records, and the two can drift.
    # This is what notices, and it belongs in the suite permanently
    # rather than in a one-off repair script.
    for _ in range(10):
        await service.draw(player.id)
    await flush_draws()

    history = DrawHistoryRepository(session)
    entries = await history.get_history(player_id=player.id)
    counted = await StatRepository(session).get_stat(
        player.id,
        AchievementStat.DRAWS_TOTAL,
    )

    assert counted == len(entries)


async def test_a_common_draw_moves_the_common_counter(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(pools=make_pools({"core-1": 1.0}))

    await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_COMMON) == 1


async def test_an_uncommon_draw_moves_the_uncommon_counter(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(pools=make_pools({"core-2": 1.0}))

    await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_UNCOMMON) == 1


async def test_a_rare_draw_moves_the_rare_counter(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(pools=make_pools({"core-3": 1.0}))

    await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_RARE) == 1


async def test_a_rarity_in_no_bucket_moves_only_the_total(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    # `holo-4` is a rare holo, which `is_common`, `is_uncommon` and
    # `is_rare` all decline. No counter claims it, so an achievement
    # for one needs its own stat rather than a bucket quietly widened
    # to hold it.
    service = make_service(pools=make_pools({"holo-4": 1.0}))

    await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 1
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_COMMON) == 0
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_UNCOMMON) == 0
    assert await stats.get_stat(player.id, AchievementStat.DRAWS_RARE) == 0


async def test_a_second_copy_of_a_print_moves_the_duplicate_counter(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(pools=make_pools({"core-1": 1.0}))

    await service.draw(player.id)
    await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(
        player.id,
        AchievementStat.DRAWS_DUPLICATE,
    ) == 1


async def test_a_first_copy_of_a_print_moves_no_duplicate_counter(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(pools=make_pools({"core-1": 1.0}))

    result = await service.draw(player.id)

    stats = StatRepository(session)
    assert result.is_duplicate_print is False
    assert await stats.get_stat(
        player.id,
        AchievementStat.DRAWS_DUPLICATE,
    ) == 0


async def test_rare_draws_in_a_row_build_the_streak(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(pools=make_pools({"core-3": 1.0}))

    for _ in range(3):
        await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(
        player.id,
        AchievementStat.DRAWS_RARE_STREAK,
    ) == 3


async def test_a_holo_draw_continues_the_rare_streak(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    # A holo is in no rarity bucket and is still rare or better, which
    # is what the streak counts.
    service = make_service(pools=make_pools({"holo-4": 1.0}))

    await service.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(
        player.id,
        AchievementStat.DRAWS_RARE_STREAK,
    ) == 1


async def test_a_common_draw_breaks_the_rare_streak(
    make_service,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    rares   = make_service(pools=make_pools({"core-3": 1.0}))
    commons = make_service(pools=make_pools({"core-1": 1.0}))

    await rares.draw(player.id)
    await rares.draw(player.id)
    await commons.draw(player.id)

    stats = StatRepository(session)
    assert await stats.get_stat(
        player.id,
        AchievementStat.DRAWS_RARE_STREAK,
    ) == 0


async def test_a_draw_reports_when_it_happened(
    service: DrawService,
    player,
) -> None:
    # The achievement event is judged on the time of the draw rather
    # than on the clock at evaluation time, so the result carries it.
    before = datetime.now(UTC)

    result = await service.draw(player.id)

    assert before <= result.drawn_at <= datetime.now(UTC)
    assert result.owned_prints == 1


# ── Pool Availability ─────────────────────────────────────────────────────────

async def test_an_empty_pool_refuses_the_draw(
    make_service,
    empty_pools,
    player,
) -> None:
    service = make_service(pools=empty_pools, pity={"enabled": False})

    with pytest.raises(DrawPoolUnavailable):
        await service.draw(player.id)


async def test_a_refused_draw_writes_nothing(
    make_service,
    empty_pools,
    buffer:  DrawBuffer,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(pools=empty_pools, pity={"enabled": False})

    with pytest.raises(DrawPoolUnavailable):
        await service.draw(player.id)

    assert await CopyRepository(session).count_by_player(player.id) == 0
    assert await DrawHistoryRepository(session).count_by_player(player.id) == 0
    assert buffer.is_empty


async def test_an_empty_pity_pool_falls_back_to_the_standard_pool(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    # A misconfigured pity pool must not deny a draw the player earned.

    service = make_service(pools=make_pools({"core-1": 1.0}, pity={"holo-4": 0.0}))

    await PityRepository(session).set_pity(player.id, 3)
    result = await service.draw(player.id)

    assert result.was_pity is False
    assert result.pool_id == "drawpool"


async def test_a_missing_pity_pool_falls_back_to_the_standard_pool(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}))

    await PityRepository(session).set_pity(player.id, 3)
    result = await service.draw(player.id)

    assert result.pool_id == "drawpool"


async def test_pool_is_drawable_reports_an_unknown_pool_as_undrawable(
    service: DrawService,
) -> None:
    assert service.pool_is_drawable("nope") is False
    assert service.pool_is_drawable() is True


# ── Cache Consistency ─────────────────────────────────────────────────────────

async def test_a_print_missing_from_the_catalog_is_a_fault(
    make_pools,
    make_service,
    player,
) -> None:
    # The pool is built from the catalog, so this is structurally
    # impossible in production: it means the two were rebuilt out of
    # step, which is a bug to surface rather than a state to route
    # around.

    service = make_service(pools=make_pools({"not-a-print": 1.0}), pity={"enabled": False})

    with pytest.raises(DrawPoolInconsistencyError):
        await service.draw(player.id)


# ── Grants ────────────────────────────────────────────────────────────────────

async def test_a_specific_grant_issues_the_named_print(
    service: DrawService,
    player,
) -> None:
    result = await service.draw_specific(player.id, "holo-4a")

    assert result.print.id == "holo-4a"
    assert result.copy.print_id == "holo-4a"


async def test_a_grant_reports_the_prints_real_odds(
    service: DrawService,
    player,
) -> None:
    # So a forced draw is never logged as if it had been rolled at some
    # other rate. The test pool gives every print an equal fifth.
    result = await service.draw_specific(player.id, "core-1")

    assert result.odds == pytest.approx(0.2)


async def test_a_grant_of_a_print_outside_the_pool_reports_zero_odds(
    make_pools,
    make_service,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})

    result = await service.draw_specific(player.id, "holo-4a")

    assert result.odds == 0.0


async def test_a_grant_is_committed_like_a_draw(
    service:     DrawService,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    result = await service.draw_specific(player.id, "core-1")
    await flush_draws()

    assert await CopyRepository(session).count_by_player(player.id) == 1
    assert await DrawHistoryRepository(session).count_by_player(player.id) == 1
    assert result.xp > 0


# ── Level-Up Messages ─────────────────────────────────────────────────────────

# A draw paying enough XP to cross level 2, which is 155 on the
# curve. `_pay` reads the player's target on that draw and nothing
# else does, so these are the only cases that reach it.
LEVELLING = {"rarity_rewards": {"tcg_common": {"xp": 200, "currencies": {}}}}


async def test_a_levelling_draw_carries_the_target_the_player_chose(
    make_service,
    session: AsyncSession,
    player,
) -> None:
    await SettingRepository(session).set_setting(
        player.id,
        Setting.LEVEL_UP_MESSAGES,
        NotifyTarget.DM,
    )
    service = make_service(rewards = LEVELLING)

    result = await service.draw_specific(player.id, "core-1")

    assert result.level_up is not None
    assert result.level_up_target is NotifyTarget.DM


async def test_a_player_who_never_chose_gets_the_channel(
    make_service,
    player,
) -> None:
    service = make_service(rewards = LEVELLING)

    result = await service.draw_specific(player.id, "core-1")

    assert result.level_up is not None
    assert result.level_up_target is NotifyTarget.CHANNEL


async def test_a_player_on_off_levels_up_with_nothing_to_announce(
    make_service,
    session: AsyncSession,
    player,
) -> None:
    """
    The level still happens; only the message is dropped.

    `level_up` is what the cog announces, so leaving it None is the
    whole of switching the message off. The XP has to land anyway.
    """
    await SettingRepository(session).set_setting(
        player.id,
        Setting.LEVEL_UP_MESSAGES,
        NotifyTarget.OFF,
    )
    service = make_service(rewards = LEVELLING)

    result = await service.draw_specific(player.id, "core-1")

    assert result.level_up is None
    assert result.level_up_target is NotifyTarget.OFF
    assert await LevelRepository(session).get_xp(player.id) >= 155


async def test_a_draw_that_levels_nobody_names_no_target(
    service: DrawService,
    player,
) -> None:
    # `OFF` beside a None grant, so the two cannot be read as
    # disagreeing about whether there is anything to send.
    result = await service.draw_specific(player.id, "core-1")

    assert result.level_up is None
    assert result.level_up_target is NotifyTarget.OFF


# ── Discards ──────────────────────────────────────────────────────────────────
#
# The discard table in `build_config` lists the common, the uncommon and
# the holo, and deliberately leaves `tcg_rare` out — so `core-1` is the
# card that pays and `core-3` is the one that pays nothing.

async def test_discarding_pays_the_coins_for_the_rarity(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    result  = await service.draw(player.id)
    balance = BalanceRepository(session)
    before  = await balance.get_balance(player.id, Currency.COIN)

    outcome = await service.discard(player.id, result.copy.id)

    assert outcome.coins   == 2
    assert outcome.balance == before + 2
    assert await balance.get_balance(player.id, Currency.COIN) == before + 2


async def test_discarding_pays_nothing_for_an_unlisted_rarity(
    make_pools,
    make_service,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-3": 1.0}),
        pity  = {"enabled": False},
    )
    result = await service.draw(player.id)

    outcome = await service.discard(player.id, result.copy.id)

    assert outcome.coins == 0


async def test_a_discarded_copy_leaves_the_collection(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    result = await service.draw(player.id)

    await service.discard(player.id, result.copy.id)

    copies = CopyRepository(session)
    assert await copies.get(result.copy.id) is None
    assert await copies.count_by_card(result.card.id, player_id=player.id) == 0


async def test_a_discarded_copy_stays_in_the_draw_log(
    make_pools,
    make_service,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    """
    The draw survives the discard, because it happened.

    `DrawResult.total_drawn` counts from the log rather than from owned
    copies for exactly this reason: a player who drew a card and threw
    it away has still drawn it once.
    """
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    result = await service.draw(player.id)

    await service.discard(player.id, result.copy.id)
    await flush_draws()

    drawn = await DrawHistoryRepository(session).count_by_card_for_player(
        player_id = player.id,
        card_id   = result.card.id,
    )
    assert drawn == 1

async def test_a_discarded_copy_cannot_be_discarded_again(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    """
    The second attempt is refused rather than paid.

    The view retires its controls on the first press, so this is the
    guard behind that: a soft deleted copy is no longer visible to
    `get`, which is what stops a second press paying for the same card
    twice.
    """
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    result = await service.draw(player.id)
    await service.discard(player.id, result.copy.id)
    balance = BalanceRepository(session)
    paid    = await balance.get_balance(player.id, Currency.COIN)

    with pytest.raises(CopyNotDiscardable):
        await service.discard(player.id, result.copy.id)

    assert await balance.get_balance(player.id, Currency.COIN) == paid


async def test_discarding_another_players_copy_is_refused(
    make_player,
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    result = await service.draw(player.id)
    other  = await make_player()

    with pytest.raises(CopyNotDiscardable):
        await service.discard(other.id, result.copy.id)

    assert await CopyRepository(session).get(result.copy.id) is not None


async def test_discarding_logs_the_payment(
    flush_transactions: Callable,
    make_pools,
    make_service,
    session:            AsyncSession,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    result = await service.draw(player.id)

    await service.discard(player.id, result.copy.id)
    await flush_transactions()

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = player.id,
    )
    discards = [e for e in entries if e.type is PaymentType.CARD_DISCARD]

    assert len(discards) == 1
    assert discards[0].currency  is Currency.COIN
    assert discards[0].amount    == 2
    assert discards[0].reference == str(result.copy.id)


async def test_a_discard_that_pays_nothing_logs_nothing(
    flush_transactions: Callable,
    make_pools,
    make_service,
    session:            AsyncSession,
    player,
) -> None:
    """
    A rarity the table does not list writes no payment row.

    `payment_history` refuses a zero amount outright, so a row for the
    nothing it paid would fail the whole batch it landed in.
    """
    service = make_service(
        pools = make_pools({"core-3": 1.0}),
        pity  = {"enabled": False},
    )
    result = await service.draw(player.id)

    await service.discard(player.id, result.copy.id)
    await flush_transactions()

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = player.id,
    )

    assert [e for e in entries if e.type is PaymentType.CARD_DISCARD] == []


# ── Previews ──────────────────────────────────────────────────────────────────

async def test_a_preview_writes_nothing(
    service: DrawService,
    buffer:  DrawBuffer,
    session: AsyncSession,
    player,
) -> None:
    await service.preview_pool(player.id)

    assert await CopyRepository(session).count_by_player(player.id) == 0
    assert await DrawHistoryRepository(session).count_by_player(player.id) == 0
    assert buffer.is_empty


async def test_a_preview_honours_the_players_pity(
    make_pools,
    make_service,
    session: AsyncSession,
    player,
) -> None:

    service = make_service(pools=make_pools({"core-1": 1.0}, pity={"holo-4": 1.0}))

    await PityRepository(session).set_pity(player.id, 3)
    outcome = await service.preview_pool(player.id)

    assert outcome.was_pity is True
    assert outcome.pool_id == "pitypool"


# ── Determinism ───────────────────────────────────────────────────────────────

async def test_the_same_seed_produces_the_same_draw(
    session: AsyncSession,
    store,
    pools,
    player,
) -> None:
    # Both the pool roll and every reward roll go through the injected rng,
    # so one seed fixes the whole draw. That is what lets the reward tests
    # above assert exact figures.

    config = build_config(pity={"enabled": False})
    leveling = build_leveling_config()

    def build(seed: int) -> DrawService:
        return DrawService(
            session,
            catalog = store,
            pools   = pools,
            unlocks = leveling.unlocks,
            rng     = Random(seed),
            **config_kwargs(config),
        )

    first  = await build(7).draw(player.id)
    second = await build(7).draw(player.id)

    assert first.print.id == second.print.id
    assert first.xp == second.xp
    assert first.earnings == second.earnings


# ── The Player's Day ──────────────────────────────────────────────────────────

# The daily bonus and the daily claim cut on the same boundary now, so
# these pin the two directions a zone moves it. Both freeze the clock:
# whether a draw is the first of the day depends on what time it is, and
# a test reading the real clock would pass or fail by the hour.
#
# Auckland is +13 in March and Honolulu is -10, the widest pair the enum
# offers either side of UTC.

NOW_LATE  = datetime(2026, 3, 15, 23, 0, tzinfo=UTC)
NOW_EARLY = datetime(2026, 3, 15,  1, 0, tzinfo=UTC)


class FrozenClock:
    """Stands in for `datetime` in the draw service, fixing `now`."""

    def __init__(self, at: datetime) -> None:
        self.at = at

    def now(self, tz: Any = UTC) -> datetime:
        return self.at.astimezone(tz)


async def set_zone(
    session:   AsyncSession,
    player_id: int,
    zone:      ZoneInfo,
) -> None:
    """Put the player in one zone, as `/settings` would."""
    await SettingRepository(session).set_setting(
        player_id, Setting.ACCOUNT_TIMEZONE, zone,
    )


async def age_last_draw(
    session:   AsyncSession,
    player_id: int,
    to:        datetime,
) -> None:
    """Move the player's only written draw to a stated moment."""
    history = DrawHistoryRepository(session)
    entries = await history.get_history(player_id=player_id)

    entries[0].drawn_at = to
    await session.flush()


async def test_the_daily_bonus_fires_on_a_new_day_in_the_players_zone(
    monkeypatch: pytest.MonkeyPatch,
    make_pools,
    make_service,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    """
    The player's day has turned though UTC's has not, so it fires.

    Auckland is thirteen hours ahead, so 23:00 UTC is already noon the
    next day there. The previous draw is on the same UTC day and on the
    Auckland day before — the case the UTC check got wrong, and the
    reason a player far from UTC saw this bonus reset mid-afternoon.
    """
    daily   = {"daily_draw": {"xp": 50, "currencies": {}}}
    service = make_service(
        pools   = make_pools({"core-1": 1.0}),
        pity    = {"enabled": False},
        rewards = {"bonus_rewards": daily},
    )
    await set_zone(session, player.id, ZoneInfo("Pacific/Auckland"))

    await service.draw(player.id)
    await flush_draws()

    # The same UTC day as NOW_LATE, the Auckland day before it.
    await age_last_draw(
        session, player.id, datetime(2026, 3, 15, 1, 0, tzinfo=UTC),
    )
    monkeypatch.setattr(service_module, "datetime", FrozenClock(NOW_LATE))

    second = await service.draw(player.id)

    assert "daily_draw" in second.bonuses


async def test_the_daily_bonus_waits_for_the_players_day_to_turn(
    monkeypatch: pytest.MonkeyPatch,
    make_pools,
    make_service,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    """
    A UTC day turning is not enough when the player's has not.

    The other direction, and the one that would pay twice. Honolulu is
    ten hours behind, so 01:00 UTC is still mid-afternoon the previous
    day there. The earlier draw is on the UTC day before and the same
    Honolulu day, so this bonus has already been paid for it.
    """
    daily   = {"daily_draw": {"xp": 50, "currencies": {}}}
    service = make_service(
        pools   = make_pools({"core-1": 1.0}),
        pity    = {"enabled": False},
        rewards = {"bonus_rewards": daily},
    )
    await set_zone(session, player.id, ZoneInfo("Pacific/Honolulu"))

    await service.draw(player.id)
    await flush_draws()

    # The UTC day before NOW_EARLY, the same Honolulu day as it.
    await age_last_draw(
        session, player.id, datetime(2026, 3, 14, 20, 0, tzinfo=UTC),
    )
    monkeypatch.setattr(service_module, "datetime", FrozenClock(NOW_EARLY))

    second = await service.draw(player.id)

    assert "daily_draw" not in second.bonuses
