from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError

from lib.enums import AchievementStat

if TYPE_CHECKING:
    from database.models import Player
    from database.repositories.players import StatRepository


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_stats_declares_the_expected_tiers(
    stat_repo: StatRepository,
) -> None:
    assert stat_repo.PLAYER_KEY == "player_id"
    assert stat_repo._primary_key == ["player_id", "stat"]
    assert not hasattr(stat_repo, "soft_delete")


# ── Bumping ───────────────────────────────────────────────────────────────────

async def test_a_bump_creates_the_row_at_the_amount(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 1})

    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 1


async def test_a_second_bump_adds_to_the_existing_row(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 1})
    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 4})

    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 5


async def test_one_bump_moves_every_counter_it_names(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    # A draw moves the total and the rarity bucket in one statement, so
    # the per-row increment has to come back out of `excluded` rather
    # than from one amount shared by both rows.
    await stat_repo.add_stats(player.id, {
        AchievementStat.DRAWS_TOTAL: 1,
        AchievementStat.DRAWS_RARE:  3,
    })

    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 1
    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_RARE) == 3


async def test_a_mixed_bump_creates_one_row_and_adds_to_another(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 2})

    await stat_repo.add_stats(player.id, {
        AchievementStat.DRAWS_TOTAL:  1,
        AchievementStat.DRAWS_COMMON: 1,
    })

    total  = await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL)
    common = await stat_repo.get_stat(player.id, AchievementStat.DRAWS_COMMON)

    assert total  == 3
    assert common == 1


async def test_an_empty_bump_writes_nothing(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.add_stats(player.id, {})

    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 0


async def test_a_bump_for_an_unregistered_player_is_rejected(
    stat_repo: StatRepository,
) -> None:
    # The foreign key is the guarantee that a lazily-written row is
    # still only written for a demand a real account made. The insert
    # is executed rather than queued, so it raises here and not at the
    # flush.
    with pytest.raises(IntegrityError):
        await stat_repo.add_stats(999_999_999, {AchievementStat.DRAWS_TOTAL: 1})


# ── Writing ───────────────────────────────────────────────────────────────────

async def test_a_write_creates_the_row_at_the_figure(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.set_stats(player.id, {AchievementStat.DRAWS_RARE_STREAK: 2})

    counted = await stat_repo.get_stat(
        player.id,
        AchievementStat.DRAWS_RARE_STREAK,
    )

    assert counted == 2


async def test_a_write_replaces_whatever_the_row_held(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    # What a broken streak needs: the figure goes down, which no
    # number of bumps could do.
    streak = AchievementStat.DRAWS_RARE_STREAK

    await stat_repo.add_stats(player.id, {streak: 3})
    await stat_repo.set_stats(player.id, {streak: 0})

    assert await stat_repo.get_stat(player.id, streak) == 0


async def test_an_empty_write_writes_nothing(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 4})

    await stat_repo.set_stats(player.id, {})

    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 4


# ── Reading ───────────────────────────────────────────────────────────────────

async def test_a_counter_with_no_row_reads_as_zero(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    # A missing row and a zero count are the same statement about the
    # world, so a read of one is 0 rather than None.
    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_RARE) == 0


async def test_one_players_counters_are_not_anothers(
    stat_repo:   StatRepository,
    make_player,
    player:      Player,
) -> None:
    other = await make_player()

    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 1})
    await stat_repo.add_stats(other.id, {AchievementStat.DRAWS_TOTAL: 7})

    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 1
    assert await stat_repo.get_stat(other.id, AchievementStat.DRAWS_TOTAL) == 7


# ── Reading Several ───────────────────────────────────────────────────────────

async def test_several_counters_come_back_in_one_read(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.add_stats(player.id, {
        AchievementStat.DRAWS_TOTAL: 9,
        AchievementStat.DRAWS_RARE:  2,
    })

    held = await stat_repo.get_stats(player.id, [
        AchievementStat.DRAWS_TOTAL,
        AchievementStat.DRAWS_RARE,
    ])

    assert held == {
        AchievementStat.DRAWS_TOTAL: 9,
        AchievementStat.DRAWS_RARE:  2,
    }


async def test_a_counter_with_no_row_is_filled_in_as_zero(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    # An evaluation reads whatever its candidates name, and a
    # candidate reading a counter the player has never moved must get
    # an answer rather than a missing key.
    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 3})

    held = await stat_repo.get_stats(player.id, [
        AchievementStat.DRAWS_TOTAL,
        AchievementStat.DRAWS_COMMON,
    ])

    assert held == {
        AchievementStat.DRAWS_TOTAL:  3,
        AchievementStat.DRAWS_COMMON: 0,
    }


async def test_only_the_counters_asked_about_come_back(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    await stat_repo.add_stats(player.id, {
        AchievementStat.DRAWS_TOTAL: 1,
        AchievementStat.DRAWS_RARE:  1,
    })

    held = await stat_repo.get_stats(
        player.id, [AchievementStat.DRAWS_RARE],
    )

    assert held == {AchievementStat.DRAWS_RARE: 1}


async def test_reading_no_counters_reads_nothing(
    stat_repo: StatRepository,
    player:    Player,
) -> None:
    assert await stat_repo.get_stats(player.id, []) == {}


async def test_one_players_counters_are_not_anothers_in_a_multi_read(
    stat_repo:   StatRepository,
    make_player,
    player:      Player,
) -> None:
    other = await make_player()
    await stat_repo.add_stats(other.id, {AchievementStat.DRAWS_TOTAL: 7})

    held = await stat_repo.get_stats(
        player.id, [AchievementStat.DRAWS_TOTAL],
    )

    assert held == {AchievementStat.DRAWS_TOTAL: 0}


# ── Removal ───────────────────────────────────────────────────────────────────

async def test_clear_removes_one_players_rows(
    stat_repo:   StatRepository,
    make_player,
    player:      Player,
) -> None:
    other = await make_player()
    await stat_repo.add_stats(player.id, {AchievementStat.DRAWS_TOTAL: 1})
    await stat_repo.add_stats(other.id, {AchievementStat.DRAWS_TOTAL: 1})

    await stat_repo.clear(player.id)

    assert await stat_repo.get_stat(player.id, AchievementStat.DRAWS_TOTAL) == 0
    assert await stat_repo.get_stat(other.id, AchievementStat.DRAWS_TOTAL) == 1
