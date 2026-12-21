from __future__ import annotations
from typing import TYPE_CHECKING

from api.leveling import (
    xp_for_next_level,
    MAX_LEVEL,
)
from database.repositories import (
    SettingRepository,
    LevelRepository,
)
from lib.enums import (
    NotifyTarget,
    Setting,
    Unlock,
)

from .conftest import full_curve

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.leveling import LevelingService


def xp_for(level: int) -> int:
    """
    Total XP that puts a player exactly at the start of `level`.

    The curve is stated per level rather than cumulatively, so a test
    wanting "level 4" has to sum the three steps that get there.

    Parameters
    ----------
    level : `int`
        The level to reach.

    Returns
    -------
    `int`
        The total XP needed.
    """
    return sum(xp_for_next_level(step) for step in range(1, level))


# ── Reading ───────────────────────────────────────────────────────────────────

async def test_a_player_who_has_earned_nothing_is_level_one(
    service:    LevelingService,
    registered: int,
) -> None:
    progression = await service.load(registered)

    assert progression.level == 1
    assert progression.xp == 0
    assert progression.progress == 0.0
    assert not progression.is_max


async def test_the_level_is_derived_from_total_xp(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    await LevelRepository(session).add_xp(registered, xp_for(4))

    progression = await service.load(registered)

    assert progression.level == 4
    assert progression.xp == xp_for(4)


async def test_progress_is_the_fraction_through_the_current_level(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    into = xp_for_next_level(2) // 4
    await LevelRepository(session).add_xp(registered, xp_for(2) + into)

    progression = await service.load(registered)

    assert progression.level == 2
    assert progression.progress == into / xp_for_next_level(2)


async def test_progress_is_full_at_the_maximum_level(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    # The curve still names a threshold at the cap, so an unguarded
    # fraction would draw a part-filled bar promising a level that is
    # not coming.
    await LevelRepository(session).add_xp(registered, xp_for(MAX_LEVEL))

    progression = await service.load(registered)

    assert progression.level == MAX_LEVEL
    assert progression.is_max
    assert progression.progress == 1.0


# ── Unlocks: reconciling ──────────────────────────────────────────────────────

async def test_loading_grants_every_unlock_the_player_has_reached(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    # The self-healing backfill: a player who was already level 3 when
    # the table was created has no rows until something reads them.
    await LevelRepository(session).add_xp(registered, xp_for(3))

    progression = await service.load(registered)

    assert progression.unlocked == {
        Unlock.WISHLIST,
        Unlock.LOTTERY,
        Unlock.TRADING,
    }


async def test_an_unreached_unlock_is_not_granted(
    service:    LevelingService,
    registered: int,
) -> None:
    progression = await service.load(registered)

    assert Unlock.LOTTERY not in progression.unlocked


async def test_reconciling_twice_grants_nothing_the_second_time(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    await LevelRepository(session).add_xp(registered, xp_for(3))

    first  = await service.ensure_unlocks(registered, 3)
    second = await service.ensure_unlocks(registered, 3)

    assert len(first) == 3
    assert second == []


async def test_a_reconcile_reports_what_it_granted_in_curve_order(
    service:    LevelingService,
    registered: int,
) -> None:
    granted = await service.ensure_unlocks(registered, 3)

    assert granted == [Unlock.WISHLIST, Unlock.LOTTERY, Unlock.TRADING]


async def test_an_unlock_with_no_level_is_never_granted(
    make_service,
    registered: int,
) -> None:
    # Null means unreachable, so no level is high enough to pay it.
    service = make_service(
        unlocks = full_curve(1) | {Unlock.COINFLIPS.value: None},
    )

    granted = await service.ensure_unlocks(registered, MAX_LEVEL)

    assert Unlock.COINFLIPS not in granted


# ── Unlocks: permanence ───────────────────────────────────────────────────────

async def test_raising_an_unlocks_level_does_not_revoke_it(
    make_service,
    registered: int,
) -> None:
    # The requirement the whole design is built around. The levels in
    # `leveling.yml` are placeholders and will be retuned; a player who
    # has earned a feature keeps it whatever the curve says later.
    earned_on = make_service(unlocks=full_curve(1))
    await earned_on.ensure_unlocks(registered, 1)

    retuned = make_service(unlocks=full_curve(50))
    progression = await retuned.load(registered)

    assert Unlock.WISHLIST in progression.unlocked
    assert len(progression.unlocked) == len(Unlock)


async def test_an_unlock_kept_past_its_raised_level_is_not_offered_again(
    make_service,
    registered: int,
) -> None:
    # `next_unlock` resolves against what the player holds rather than
    # against their level, so a feature they already have is never
    # advertised back to them as something still to come.
    earned_on = make_service(unlocks={Unlock.WISHLIST.value: 1} | full_curve(9))
    await earned_on.ensure_unlocks(registered, 1)

    retuned = make_service(unlocks=full_curve(50))
    progression = await retuned.load(registered)

    assert progression.next_unlock is not None
    assert progression.next_unlock.unlock is not Unlock.WISHLIST


async def test_lowering_an_unlocks_level_grants_it_on_the_next_read(
    make_service,
    session:    AsyncSession,
    registered: int,
) -> None:
    # The safe direction. Retuning down is how an operator hands a
    # feature to everyone who has already passed the new level.
    await LevelRepository(session).add_xp(registered, xp_for(2))

    strict = make_service(unlocks=full_curve(40))
    assert (await strict.load(registered)).unlocked == frozenset()

    relaxed = make_service(unlocks=full_curve(2))
    assert len((await relaxed.load(registered)).unlocked) == len(Unlock)


# ── The next unlock ───────────────────────────────────────────────────────────

async def test_the_next_unlock_is_the_nearest_one_not_held(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    await LevelRepository(session).add_xp(registered, xp_for(3))

    progression = await service.load(registered)

    assert progression.next_unlock is not None
    assert progression.next_unlock.unlock is Unlock.MARKETPLACE
    assert progression.next_unlock.level == 4


async def test_there_is_no_next_unlock_once_every_one_is_held(
    make_service,
    registered: int,
) -> None:
    service = make_service(unlocks=full_curve(1))

    progression = await service.load(registered)

    assert progression.next_unlock is None


async def test_an_unlock_with_no_level_is_not_offered_as_the_next_one(
    make_service,
    registered: int,
) -> None:
    service = make_service(
        unlocks = full_curve(1) | {Unlock.COINFLIPS.value: None},
    )

    progression = await service.load(registered)

    assert progression.next_unlock is None


# ── Granting XP ───────────────────────────────────────────────────────────────

async def test_a_grant_that_crosses_no_threshold_is_not_a_level_up(
    service:    LevelingService,
    registered: int,
) -> None:
    grant = await service.grant_xp(registered, 1)

    assert grant.total_xp == 1
    assert grant.level == 1
    assert not grant.levelled_up
    assert grant.unlocked == []


async def test_a_grant_that_crosses_a_threshold_reports_the_level_up(
    service:    LevelingService,
    registered: int,
) -> None:
    grant = await service.grant_xp(registered, xp_for(2))

    assert grant.level == 2
    assert grant.levelled_up
    # Both, not just the level-2 one. A player holds no rows until
    # something reconciles them, so the first level-up is also the
    # first grant of everything below it.
    assert grant.unlocked == [Unlock.WISHLIST, Unlock.LOTTERY]


async def test_a_level_up_stamps_when_it_happened(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    # `mark_level_up` had never run against a real player before this
    # service existed: the draw credited XP through the repository,
    # which only ever knows the new total.
    await service.grant_xp(registered, xp_for(2))

    record = await LevelRepository(session).get_level(registered)

    assert record is not None
    assert record.last_level_up is not None


async def test_a_grant_below_a_threshold_leaves_the_stamp_alone(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    await service.grant_xp(registered, 1)

    record = await LevelRepository(session).get_level(registered)

    assert record is not None
    assert record.last_level_up is None


async def test_a_grant_spanning_several_levels_pays_every_unlock(
    service:    LevelingService,
    registered: int,
) -> None:
    grant = await service.grant_xp(registered, xp_for(4))

    assert grant.level == 4
    assert grant.unlocked == [
        Unlock.WISHLIST,
        Unlock.LOTTERY,
        Unlock.TRADING,
        Unlock.MARKETPLACE,
    ]


async def test_a_grant_of_nothing_writes_nothing(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    grant = await service.grant_xp(registered, 0)

    assert grant.total_xp == 0
    assert grant.level == 1
    assert not grant.levelled_up
    assert await LevelRepository(session).get_xp(registered) == 0


async def test_grants_accumulate_across_calls(
    service:    LevelingService,
    registered: int,
) -> None:
    await service.grant_xp(registered, 30)
    grant = await service.grant_xp(registered, 20)

    assert grant.total_xp == 50


# ── The Level-Up Target ───────────────────────────────────────────────────────

# `level_up_target` is the read `DrawService._pay` goes through, and
# the only thing standing between a player's choice and whether the
# draw builds a level-up message at all.

async def test_a_player_who_never_chose_hears_about_it_in_the_channel(
    service:    LevelingService,
    registered: int,
) -> None:
    target = await service.level_up_target(registered)

    assert target is NotifyTarget.CHANNEL


async def test_an_unregistered_player_reads_the_default_target(
    service: LevelingService,
) -> None:
    # The read sits inside a draw, so an ID with no row must answer
    # rather than raise.
    assert await service.level_up_target(999_999_999) is NotifyTarget.CHANNEL


async def test_the_players_own_choice_wins_over_the_default(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    await SettingRepository(session).set_setting(
        registered,
        Setting.LEVEL_UP_MESSAGES,
        NotifyTarget.DM,
    )

    assert await service.level_up_target(registered) is NotifyTarget.DM


async def test_a_player_who_turned_it_off_reads_as_off(
    service:    LevelingService,
    session:    AsyncSession,
    registered: int,
) -> None:
    await SettingRepository(session).set_setting(
        registered,
        Setting.LEVEL_UP_MESSAGES,
        NotifyTarget.OFF,
    )

    assert await service.level_up_target(registered) is NotifyTarget.OFF
