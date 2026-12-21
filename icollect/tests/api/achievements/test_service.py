from __future__ import annotations

from zoneinfo import ZoneInfo
from typing import TYPE_CHECKING
from datetime import (
    timedelta,
    datetime,
    UTC,
)
import uuid

from database.repositories import (
    PaymentHistoryRepository,
    AchievementRepository,
    DrawHistoryRepository,
    BalanceRepository,
    SettingRepository,
    LevelRepository,
    StatRepository,
)

from lib.enums import (
    AchievementStat,
    PaymentType,
    Currency,
    Setting,
)

from api.achievements import AchievementEvent

from ...database.factories import build_player
from ...database.helpers import persist

from .conftest import (
    seen_pokedex,
    count_stat,
    triggered,
    PLAYER_ID,
)

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
    )
    from database.models import Player
    from database.types import AsyncSession


DRAW = AchievementEvent(stats=frozenset({AchievementStat.DRAWS_TOTAL}))
"""The event a draw raises, as far as a count ladder can tell."""

AT = datetime(2026, 10, 17, 12, 0, tzinfo=UTC)
"""Midday, which is inside no window and on nobody's anniversary."""


def drawn_at(when: datetime, **fields) -> AchievementEvent:
    """A draw raised at a stated moment, for a trigger reading one."""
    return AchievementEvent(
        stats = frozenset({AchievementStat.DRAWS_TOTAL}),
        at    = when,
        **fields,
    )


def ids(definitions) -> list[str]:
    """The ids of what an evaluation earned, in the order it gave."""
    return [definition.id for definition in definitions]


async def set_draws(session: AsyncSession, total: int) -> None:
    """
    Put the player's draw counter at a figure.

    Parameters
    ----------
    session : `AsyncSession`
        The test session.
    total : `int`
        The figure to set. Written as one bump, because the counter
        starts at zero.
    """
    await StatRepository(session).add_stats(
        PLAYER_ID,
        {AchievementStat.DRAWS_TOTAL: total},
    )


# ── A Ladder ──────────────────────────────────────────────────────────────────

# The proposal's own verification for this phase, written against a
# target of 100 the way it specifies it.

async def test_a_player_short_of_the_target_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(
        count_stat("draw_count_1", "draws_total", 100),
        count_stat("draw_count_2", "draws_total", 500),
    )
    await set_draws(session, 99)

    assert await service.evaluate(player.id, DRAW) == []


async def test_reaching_the_target_earns_that_tier_and_no_higher_one(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(
        count_stat("draw_count_1", "draws_total", 100),
        count_stat("draw_count_2", "draws_total", 500),
    )
    await set_draws(session, 100)

    assert ids(await service.evaluate(player.id, DRAW)) == ["draw_count_1"]


async def test_a_second_evaluation_of_the_same_event_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # The row written by the first evaluation is what takes the
    # definition out of the candidate set, so nothing is announced
    # twice for a counter that has not moved.
    service = make_service(count_stat("draw_count_1", "draws_total", 100))
    await set_draws(session, 100)

    await service.evaluate(player.id, DRAW)

    assert await service.evaluate(player.id, DRAW) == []


async def test_passing_several_tiers_at_once_earns_all_of_them(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # A backfilled veteran, or a player whose first evaluation comes
    # late. Every tier they have passed is earned in one go rather
    # than one per draw from here on.
    service = make_service(
        count_stat("draw_count_1", "draws_total", 100),
        count_stat("draw_count_2", "draws_total", 500),
        count_stat("draw_count_3", "draws_total", 1000),
    )
    await set_draws(session, 600)

    assert ids(await service.evaluate(player.id, DRAW)) == [
        "draw_count_1", "draw_count_2",
    ]


# ── What Is Recorded ──────────────────────────────────────────────────────────

async def test_what_was_earned_is_written_as_a_row(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(count_stat("draw_count_1", "draws_total", 1))
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)

    earned = await AchievementRepository(session).get_earned(player.id)
    assert earned == {"draw_count_1"}


async def test_an_evaluation_that_earns_nothing_writes_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(count_stat("draw_count_1", "draws_total", 100))
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)

    assert await AchievementRepository(session).get_earned(player.id) == set()


# ── A Counter With No Row ─────────────────────────────────────────────────────

async def test_a_counter_the_player_has_never_moved_reads_as_zero(
    make_service,
    player: Player,
) -> None:
    # No `player_stats` row exists at all here, which is the state
    # every account starts in.
    service = make_service(count_stat("draw_count_1", "draws_total", 1))

    assert await service.evaluate(player.id, DRAW) == []


# ── Set Coverage ──────────────────────────────────────────────────────────────

async def test_a_complete_set_is_earned(
    make_service,
    make_seen,
    player: Player,
) -> None:
    service = make_service(seen_pokedex("kanto_starters", [1, 4, 7]))
    await make_seen(player.id, 1, 4, 7)

    event = AchievementEvent(numbers=frozenset({7}))

    assert ids(await service.evaluate(player.id, event)) == ["kanto_starters"]


async def test_a_partial_set_is_not_earned(
    make_service,
    make_seen,
    player: Player,
) -> None:
    service = make_service(seen_pokedex("kanto_starters", [1, 4, 7]))
    await make_seen(player.id, 1, 4)

    event = AchievementEvent(numbers=frozenset({4}))

    assert await service.evaluate(player.id, event) == []


async def test_any_is_earned_on_one_of_them(
    make_service,
    make_seen,
    player: Player,
) -> None:
    service = make_service(
        seen_pokedex("legendary_birds", [144, 145, 146], comparison="any"),
    )
    await make_seen(player.id, 145)

    event = AchievementEvent(numbers=frozenset({145}))

    assert ids(await service.evaluate(player.id, event)) == [
        "legendary_birds",
    ]


# ── A Prerequisite ────────────────────────────────────────────────────────────

async def test_a_prerequisite_is_earned_first_and_its_dependent_next(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Both targets are satisfied, and the chain is still walked one
    # evaluation at a time: the prerequisite is judged against what
    # the player held when the evaluation started.
    service = make_service(
        count_stat("tier_1", "draws_total", 1),
        count_stat("tier_2", "draws_total", 1, requires="tier_1"),
    )
    await set_draws(session, 5)

    assert ids(await service.evaluate(player.id, DRAW)) == ["tier_1"]
    assert ids(await service.evaluate(player.id, DRAW)) == ["tier_2"]


# ── No Definitions ────────────────────────────────────────────────────────────

async def test_a_service_over_no_definitions_earns_nothing(
    make_service,
    player: Player,
) -> None:
    # The state an unconfigured achievements section leaves the
    # runtime in, so a caller does not branch on it.
    service = make_service()

    assert await service.evaluate(player.id, DRAW) == []


# ── Rewards ───────────────────────────────────────────────────────────────────

async def test_an_earned_reward_moves_the_balance(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(
        count_stat("draw_count_1", "draws_total", 1, reward={
            "xp": 50,
            "currency": {"coin": 250, "gold": 2},
        }),
    )
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)

    balances = BalanceRepository(session)
    assert await balances.get_balance(player.id, Currency.COIN) == 250
    assert await balances.get_balance(player.id, Currency.GOLD) == 2


async def test_an_earned_reward_grants_its_xp(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Through `LevelingService` rather than the repository, so a grant
    # that crosses a level writes what that level unlocks.
    service = make_service(
        count_stat("draw_count_1", "draws_total", 1, reward={"xp": 400}),
    )
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)

    assert await LevelRepository(session).get_xp(player.id) == 400


async def test_an_earned_reward_writes_one_ledger_entry_per_currency(
    flush_transactions: Callable[[], Awaitable[int]],
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(
        count_stat("draw_count_1", "draws_total", 1, reward={
            "currency": {"coin": 250, "gold": 2},
        }),
    )
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)
    await flush_transactions()

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = player.id,
    )

    assert len(entries) == 2
    assert {entry.currency for entry in entries} == {
        Currency.COIN, Currency.GOLD,
    }
    assert {entry.type for entry in entries} == {
        PaymentType.ACHIEVEMENT_REWARD,
    }
    assert {entry.reference for entry in entries} == {"draw_count_1"}


async def test_each_achievement_is_audited_under_its_own_id(
    flush_transactions: Callable[[], Awaitable[int]],
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Two tiers passed at once are paid one at a time, because the
    # ledger entry names what paid and a summed credit could only name
    # one of them.
    service = make_service(
        count_stat("tier_1", "draws_total", 1, reward={
            "currency": {"coin": 100},
        }),
        count_stat("tier_2", "draws_total", 2, reward={
            "currency": {"coin": 200},
        }),
    )
    await set_draws(session, 2)

    await service.evaluate(player.id, DRAW)
    await flush_transactions()

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = player.id,
    )

    assert {(entry.reference, entry.amount) for entry in entries} == {
        ("tier_1", 100),
        ("tier_2", 200),
    }
    assert await BalanceRepository(session).get_balance(
        player.id, Currency.COIN,
    ) == 300


async def test_a_definition_with_no_reward_pays_nothing(
    flush_transactions: Callable[[], Awaitable[int]],
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # The field is optional, so an achievement that is its own reward
    # needs no block and writes no ledger row.
    service = make_service(count_stat("draw_count_1", "draws_total", 1))
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)

    assert await flush_transactions() == 0
    assert await BalanceRepository(session).get_balance(
        player.id, Currency.COIN,
    ) == 0


async def test_a_reward_is_not_paid_twice(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # The row written by the first evaluation is what stops the
    # second one paying again.
    service = make_service(
        count_stat("draw_count_1", "draws_total", 1, reward={
            "currency": {"coin": 250},
        }),
    )
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)
    await service.evaluate(player.id, DRAW)

    assert await BalanceRepository(session).get_balance(
        player.id, Currency.COIN,
    ) == 250


# ── The Switch ────────────────────────────────────────────────────────────────

async def test_a_disabled_service_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Read here rather than by the caller, so a draw does not have to
    # look at another feature's section to find out whether to ask.
    service = make_service(
        count_stat("draw_count_1", "draws_total", 1, reward={
            "currency": {"coin": 250},
        }),
        enabled = False,
    )
    await set_draws(session, 1)

    assert await service.evaluate(player.id, DRAW) == []
    assert await AchievementRepository(session).get_earned(player.id) == set()
    assert await BalanceRepository(session).get_balance(
        player.id, Currency.COIN,
    ) == 0


async def test_turning_it_back_on_earns_what_was_passed_while_off(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # The counters keep moving while the switch is off, because the
    # bump is in the draw's transaction and the draw does not read the
    # switch. Nothing is lost, only delayed.
    definition = count_stat("draw_count_1", "draws_total", 1)
    await set_draws(session, 1)

    await make_service(definition, enabled=False).evaluate(player.id, DRAW)

    earned = await make_service(definition).evaluate(player.id, DRAW)

    assert ids(earned) == ["draw_count_1"]


# ── The Page ──────────────────────────────────────────────────────────────────

async def test_the_board_lists_every_definition_in_file_order(
    make_service,
    player: Player,
) -> None:
    service = make_service(
        count_stat("tier_1", "draws_total", 1),
        seen_pokedex("pikachu", [25]),
        count_stat("tier_2", "draws_total", 2),
    )

    board = await service.load(player.id)

    assert [entry.definition.id for entry in board.entries] == [
        "tier_1", "pikachu", "tier_2",
    ]
    assert board.earned == 0
    assert board.total  == 3


async def test_the_board_marks_what_was_earned_and_when(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(
        count_stat("tier_1", "draws_total", 1),
        count_stat("tier_2", "draws_total", 500),
    )
    await set_draws(session, 1)
    await service.evaluate(player.id, DRAW)

    board = await service.load(player.id)
    first, second = board.entries

    assert first.is_earned  is True
    assert second.is_earned is False
    assert first.earned_at  is not None
    assert board.earned == 1
    assert board.total  == 2


async def test_an_unearned_hidden_achievement_is_not_shown_or_counted(
    make_service,
    player: Player,
) -> None:
    # The owner's rule: the total is over what a player can see is
    # there, so a secret is neither a row nor a number they are
    # missing.
    service = make_service(
        count_stat("tier_1", "draws_total", 1),
        count_stat("secret", "draws_total", 1, hidden=True),
    )

    board = await service.load(player.id)

    assert [entry.definition.id for entry in board.entries] == ["tier_1"]
    assert board.total == 1


async def test_an_earned_hidden_achievement_is_shown_but_still_uncounted(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Which is what makes `entries` longer than `total`.
    service = make_service(
        count_stat("tier_1", "draws_total", 500),
        count_stat("secret", "draws_total", 1, hidden=True),
    )
    await set_draws(session, 1)
    await service.evaluate(player.id, DRAW)

    board = await service.load(player.id)

    assert [entry.definition.id for entry in board.entries] == [
        "tier_1", "secret",
    ]
    assert board.earned == 0
    assert board.total  == 1


async def test_a_row_the_file_no_longer_defines_is_left_out(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # A withdrawn definition leaves a row with no name to render. The
    # row stays, because a definition can come back.
    await AchievementRepository(session).grant(player.id, ["retired"])

    board = await make_service(
        count_stat("tier_1", "draws_total", 1),
    ).load(player.id)

    assert [entry.definition.id for entry in board.entries] == ["tier_1"]
    assert board.earned == 0


async def test_a_board_over_no_definitions_is_empty(
    make_service,
    player: Player,
) -> None:
    board = await make_service().load(player.id)

    assert board.is_empty is True
    assert board.total    == 0


async def test_a_disabled_service_shows_an_empty_board(
    make_service,
    player: Player,
) -> None:
    # An empty board is what a page that refuses shows, so the cog
    # does not branch on the switch to decide what to draw.
    service = make_service(
        count_stat("tier_1", "draws_total", 1),
        enabled = False,
    )

    board = await service.load(player.id)

    assert board.is_empty is True
    assert board.total    == 0


async def test_loading_the_page_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Opening the page cannot earn an achievement: the evaluation runs
    # on the action that advanced one, and reading is not an action.
    service = make_service(count_stat("tier_1", "draws_total", 1))
    await set_draws(session, 1)

    await service.load(player.id)

    assert await AchievementRepository(session).get_earned(player.id) == set()


# ── Helpers For The Action Triggers ───────────────────────────────────────────

async def registered_on(session: AsyncSession, when: datetime) -> Player:
    """
    Persist a player whose account was created at that moment.

    The `player` fixture registers now, and an anniversary is a year
    on from a date, so these tests write their own row.
    """
    row = build_player(created_at=when)
    await persist(session, row)
    return row


async def log_draws(
    session:   AsyncSession,
    player_id: int,
    *,
    cards:     dict[str, datetime],
) -> None:
    """
    Write the player's draw log, one card per entry.

    `record_many` is the write that takes a `drawn_at`, and these
    triggers read the log rather than a counter, so the dates have to
    be the ones the test chose.
    """
    await DrawHistoryRepository(session).record_many([
        {
            "player_id": int(player_id),
            "print_id":  f"{card_id}_1",
            "card_id":   card_id,
            "copy_id":   uuid.uuid4(),
            "pool_id":   "standard",
            "odds":      None,
            "was_pity":  None,
            "drawn_at":  when,
        }
        for card_id, when in cards.items()
    ])


# ── A Window Of The Clock ─────────────────────────────────────────────────────

EARLY = {"method": "time_window", "start": "00:00", "end": "00:01"}


async def test_a_draw_inside_the_window_earns_it(
    make_service,
    player: Player,
) -> None:
    service = make_service(triggered("early_bird", EARLY))

    event = drawn_at(datetime(2026, 10, 17, 0, 0, 30, tzinfo=UTC))

    assert ids(await service.evaluate(player.id, event)) == ["early_bird"]


async def test_a_draw_outside_the_window_earns_nothing(
    make_service,
    player: Player,
) -> None:
    service = make_service(triggered("early_bird", EARLY))

    assert await service.evaluate(player.id, drawn_at(AT)) == []


async def test_a_window_running_over_midnight_holds_both_sides(
    make_service,
    player: Player,
) -> None:
    service = make_service(triggered("night_owl", {
        "method": "time_window",
        "start":  "23:00",
        "end":    "01:00",
    }))

    event = drawn_at(datetime(2026, 10, 17, 23, 30, tzinfo=UTC))

    assert ids(await service.evaluate(player.id, event)) == ["night_owl"]


# ── An Anniversary ────────────────────────────────────────────────────────────

ANNIVERSARY = {"method": "account_anniversary"}


async def test_a_draw_a_year_after_registering_earns_it(
    make_service,
    session: AsyncSession,
) -> None:
    service = make_service(triggered("anniversary", ANNIVERSARY))
    player  = await registered_on(
        session,
        datetime(2025, 10, 17, 9, 0, tzinfo=UTC),
    )

    event = drawn_at(AT)

    assert ids(await service.evaluate(player.id, event)) == ["anniversary"]


async def test_a_draw_on_the_day_of_registering_earns_nothing(
    make_service,
    session: AsyncSession,
) -> None:
    # An anniversary is a year on, so somebody who registers and draws
    # within the hour has not had one.
    service = make_service(triggered("anniversary", ANNIVERSARY))
    player  = await registered_on(
        session,
        datetime(2026, 10, 17, 9, 0, tzinfo=UTC),
    )

    assert await service.evaluate(player.id, drawn_at(AT)) == []


async def test_a_draw_on_any_other_day_earns_nothing(
    make_service,
    session: AsyncSession,
) -> None:
    service = make_service(triggered("anniversary", ANNIVERSARY))
    player  = await registered_on(
        session,
        datetime(2025, 3, 4, 9, 0, tzinfo=UTC),
    )

    assert await service.evaluate(player.id, drawn_at(AT)) == []


# ── A Run Of Days ─────────────────────────────────────────────────────────────

WEEK = {"method": "day_streak", "target": 7}


async def test_a_week_of_days_in_a_row_earns_the_streak(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Six logged days, plus the day of the draw being judged, which
    # the log has not been flushed for yet.
    service = make_service(triggered("lucky_seven", WEEK))
    await log_draws(session, player.id, cards={
        f"card-{back}": AT - timedelta(days=back)
        for back in range(1, 7)
    })

    assert ids(await service.evaluate(player.id, drawn_at(AT))) == [
        "lucky_seven",
    ]


async def test_a_missing_day_inside_the_run_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(triggered("lucky_seven", WEEK))
    await log_draws(session, player.id, cards={
        f"card-{back}": AT - timedelta(days=back)
        for back in (1, 2, 4, 5, 6)
    })

    assert await service.evaluate(player.id, drawn_at(AT)) == []


async def test_a_run_that_stopped_before_today_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # Seven days in a row, all of them last month. The run is counted
    # back from the day of the draw, so it has to reach it.
    service = make_service(triggered("lucky_seven", WEEK))
    await log_draws(session, player.id, cards={
        f"card-{back}": AT - timedelta(days=back)
        for back in range(30, 37)
    })

    assert await service.evaluate(player.id, drawn_at(AT)) == []


# ── A Repeated Card ───────────────────────────────────────────────────────────

async def test_a_card_drawn_inside_the_window_earns_the_repeat(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(triggered("deja_vu", {
        "method": "repeated_draw",
        "window": 2,
    }))
    await log_draws(session, player.id, cards={
        "card-old": AT - timedelta(minutes=2),
        "card-new": AT - timedelta(minutes=1),
    })

    event = drawn_at(AT, card_id="card-old")

    assert ids(await service.evaluate(player.id, event)) == ["deja_vu"]


async def test_a_card_drawn_outside_the_window_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # The window is the previous draw alone, and that was the other
    # card.
    service = make_service(triggered("deja_vu", {
        "method": "repeated_draw",
        "window": 1,
    }))
    await log_draws(session, player.id, cards={
        "card-old": AT - timedelta(minutes=2),
        "card-new": AT - timedelta(minutes=1),
    })

    event = drawn_at(AT, card_id="card-old")

    assert await service.evaluate(player.id, event) == []


async def test_a_first_draw_of_a_card_earns_no_repeat(
    make_service,
    player: Player,
) -> None:
    service = make_service(triggered("deja_vu", {
        "method": "repeated_draw",
        "window": 100,
    }))

    event = drawn_at(AT, card_id="card-new")

    assert await service.evaluate(player.id, event) == []


# ── A Capstone ────────────────────────────────────────────────────────────────

CAPSTONE = {
    "method":     "earned_achievements",
    "comparison": "all",
    "ids":        ["tier_1", "tier_2"],
}


async def test_a_capstone_is_earned_the_action_after_its_last_part(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # The earned set is read before anything is granted, so the draw
    # that completes the set cannot also earn the capstone over it.
    service = make_service(
        count_stat("tier_1", "draws_total", 1),
        count_stat("tier_2", "draws_total", 2),
        triggered("capstone", CAPSTONE),
    )
    await set_draws(session, 2)

    first = await service.evaluate(player.id, DRAW)

    assert ids(first) == ["tier_1", "tier_2"]
    assert ids(await service.evaluate(player.id, DRAW)) == ["capstone"]


async def test_a_capstone_over_a_part_not_yet_held_earns_nothing(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    service = make_service(
        count_stat("tier_1", "draws_total", 1),
        count_stat("tier_2", "draws_total", 500),
        triggered("capstone", CAPSTONE),
    )
    await set_draws(session, 1)

    await service.evaluate(player.id, DRAW)

    assert await service.evaluate(player.id, DRAW) == []


# ── The Player's Clock ────────────────────────────────────────────────────────

# Three triggers read a wall clock rather than a counter, and all three
# used to read the event's UTC instant. These pin each on the player's
# own, and every case is built so the two answers differ: a run that
# exists only locally, one that exists only in UTC, and a minute that is
# midnight in one and lunchtime in the other.
#
# What makes them differ rather than merely shift: `date()` is a floor,
# not a linear map, so one UTC day can hold two Auckland days and two
# UTC days can fold into one Honolulu day. A run of draws all at the
# same time of day would survive any offset and prove nothing.

THREE = {"method": "day_streak", "target": 3}

EARLY_BIRD = {
    "method": "time_window",
    "start":  "00:00",
    "end":    "00:01",
}


async def put_in_zone(
    session:   AsyncSession,
    player_id: int,
    zone:      ZoneInfo,
) -> None:
    """Put the player in one zone, as `/settings` would."""
    await SettingRepository(session).set_setting(
        player_id, Setting.ACCOUNT_TIMEZONE, zone,
    )


async def test_a_run_of_the_players_days_earns_the_streak(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    """
    Two draws on one UTC day are two Auckland days, and earn.

    The event is 12:00 UTC on the 15th, which is 01:00 on the 16th in
    Auckland. Both logged draws are on the 14th in UTC and on the 14th
    and 15th in Auckland, so the run reaches three of the player's days
    and only two of UTC's. Counted in UTC this earns nothing.
    """
    service = make_service(triggered("lucky_three", THREE))
    await put_in_zone(session, player.id, ZoneInfo("Pacific/Auckland"))
    await log_draws(session, player.id, cards={
        # 23:00 on the 14th in Auckland.
        "card-a": datetime(2026, 3, 14, 10, 0, tzinfo=UTC),
        # 01:00 on the 15th in Auckland.
        "card-b": datetime(2026, 3, 14, 12, 0, tzinfo=UTC),
    })

    earned = await service.evaluate(
        player.id,
        drawn_at(datetime(2026, 3, 15, 12, 0, tzinfo=UTC)),
    )

    assert ids(earned) == ["lucky_three"]


async def test_two_utc_days_folding_into_one_breaks_the_streak(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    """
    A run of three UTC days is two in Honolulu, and earns nothing.

    The mirror of the case above, and the one that would hand out an
    achievement the player did not earn. Honolulu is ten hours behind,
    so both logged draws land on the 13th there however far apart their
    UTC days are.
    """
    service = make_service(triggered("lucky_three", THREE))
    await put_in_zone(session, player.id, ZoneInfo("Pacific/Honolulu"))
    await log_draws(session, player.id, cards={
        # 19:00 on the 13th in Honolulu.
        "card-a": datetime(2026, 3, 14, 5, 0, tzinfo=UTC),
        # 10:00 on the 13th in Honolulu, on a different UTC day.
        "card-b": datetime(2026, 3, 13, 20, 0, tzinfo=UTC),
    })

    earned = await service.evaluate(
        player.id,
        drawn_at(datetime(2026, 3, 15, 5, 0, tzinfo=UTC)),
    )

    assert earned == []


async def test_the_window_reaches_the_earliest_day_of_the_run(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    """
    A draw at local midnight is in the run and before the old window.

    `since` used to be the event less `target - 1` days. A local day can
    open up to fourteen hours before the UTC day of the same date, so
    the first draw of the earliest day in a run could fall outside that
    and go unread — a streak the player had, refused over a row the
    query never saw. The window is one day wider for exactly this.
    """
    service = make_service(triggered("lucky_three", THREE))
    await put_in_zone(session, player.id, ZoneInfo("Pacific/Auckland"))
    await log_draws(session, player.id, cards={
        # 00:00 on the 14th in Auckland, and 25 hours before the event:
        # outside a two-day window, inside a three-day one.
        "card-a": datetime(2026, 3, 13, 11, 0, tzinfo=UTC),
        # 01:00 on the 15th in Auckland.
        "card-b": datetime(2026, 3, 14, 12, 0, tzinfo=UTC),
    })

    earned = await service.evaluate(
        player.id,
        drawn_at(datetime(2026, 3, 15, 12, 0, tzinfo=UTC)),
    )

    assert ids(earned) == ["lucky_three"]


async def test_the_early_bird_window_is_the_players_midnight(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    """
    `draw_early_bird` is the shipped definition this most clearly broke.

    It pays for drawing inside the first minute of the day. Judged in
    UTC, a player in Auckland had to draw at one in the afternoon to
    earn it and could never earn it at their own midnight. 11:00 UTC is
    00:00 in Auckland.
    """
    service = make_service(triggered("early_bird", EARLY_BIRD))
    await put_in_zone(session, player.id, ZoneInfo("Pacific/Auckland"))

    earned = await service.evaluate(
        player.id,
        drawn_at(datetime(2026, 3, 13, 11, 0, tzinfo=UTC)),
    )

    assert ids(earned) == ["early_bird"]


async def test_the_early_bird_window_is_not_utcs_midnight(
    make_service,
    session: AsyncSession,
    player:  Player,
) -> None:
    # The same definition at 00:00 UTC, which is where it used to pay
    # and where a player in Auckland is having lunch.
    service = make_service(triggered("early_bird", EARLY_BIRD))
    await put_in_zone(session, player.id, ZoneInfo("Pacific/Auckland"))

    earned = await service.evaluate(
        player.id,
        drawn_at(datetime(2026, 3, 13, 0, 0, tzinfo=UTC)),
    )

    assert earned == []


async def test_the_anniversary_falls_on_the_players_day(
    make_service,
    session: AsyncSession,
) -> None:
    """
    An anniversary is on the player's calendar, not on UTC's.

    The registration stays as stored, which is what a profile shows;
    what moves is the day the draw is judged to have happened on. 11:00
    UTC on the 12th is already the 13th in Auckland, so this is their
    anniversary and in UTC it is the day before it.

    Writes its own player, as the other anniversary cases do: the
    `player` fixture registers now, and an anniversary is a year on.
    """
    player  = await registered_on(
        session,
        datetime(2025, 3, 13, 9, 0, tzinfo=UTC),
    )
    service = make_service(triggered("anniversary", {
        "method": "account_anniversary",
    }))
    await put_in_zone(session, player.id, ZoneInfo("Pacific/Auckland"))

    earned = await service.evaluate(
        player.id,
        drawn_at(datetime(2026, 3, 12, 11, 0, tzinfo=UTC)),
    )

    assert ids(earned) == ["anniversary"]
