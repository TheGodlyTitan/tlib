from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database.models import PlayerAchievement

if TYPE_CHECKING:
    from database.models import Player
    from database.types import AsyncSession
    from database.repositories.players import AchievementRepository


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_achievements_declares_the_expected_tiers(
    achievement_repo: AchievementRepository,
) -> None:
    assert achievement_repo.PLAYER_KEY == "player_id"
    assert achievement_repo._primary_key == ["player_id", "achievement_id"]
    assert not hasattr(achievement_repo, "soft_delete")


# ── Granting ──────────────────────────────────────────────────────────────────

async def test_a_grant_records_each_achievement(
    achievement_repo: AchievementRepository,
    player:           Player,
) -> None:
    await achievement_repo.grant(player.id, ["draw_count_1", "draw_count_2"])

    assert await achievement_repo.get_earned(player.id) == {
        "draw_count_1",
        "draw_count_2",
    }


async def test_an_empty_grant_writes_nothing(
    achievement_repo: AchievementRepository,
    player:           Player,
) -> None:
    await achievement_repo.grant(player.id, [])

    assert await achievement_repo.get_earned(player.id) == set()


async def test_granting_the_same_achievement_twice_writes_one_row(
    achievement_repo: AchievementRepository,
    session:          AsyncSession,
    player:           Player,
) -> None:
    await achievement_repo.grant(player.id, ["draw_count_1"])
    await achievement_repo.grant(player.id, ["draw_count_1", "draw_count_2"])

    rows = await session.execute(
        select(PlayerAchievement.achievement_id)
        .where(PlayerAchievement.player_id == player.id)
    )
    assert sorted(rows.scalars()) == ["draw_count_1", "draw_count_2"]


async def test_a_repeat_grant_keeps_the_original_timestamp(
    achievement_repo: AchievementRepository,
    session:          AsyncSession,
    player:           Player,
) -> None:
    # `earned_at` is the only record of when an achievement was earned.
    # An upsert here would reset it every time evaluation reconsidered a
    # definition the player already holds.
    await achievement_repo.grant(player.id, ["draw_count_1"])
    await session.flush()
    earned_at = (await _rows(session, player)).pop().earned_at

    await achievement_repo.grant(player.id, ["draw_count_1"])
    await session.flush()

    assert (await _rows(session, player)).pop().earned_at == earned_at


async def test_an_achievement_for_an_unregistered_player_is_rejected(
    achievement_repo: AchievementRepository,
) -> None:
    # The foreign key is the guarantee that a lazily-written row is
    # still only written for a demand a real account made. The insert
    # is executed rather than queued, so it raises here and not at the
    # flush.
    with pytest.raises(IntegrityError):
        await achievement_repo.grant(999_999_999, ["draw_count_1"])


# ── Reading ───────────────────────────────────────────────────────────────────

async def test_a_player_with_no_rows_has_earned_nothing(
    achievement_repo: AchievementRepository,
    player:           Player,
) -> None:
    assert await achievement_repo.get_earned(player.id) == set()


async def test_an_id_no_definition_carries_still_reads_back(
    achievement_repo: AchievementRepository,
    player:           Player,
) -> None:
    # An achievement id is authored in the YAML, so a withdrawn
    # definition leaves a row naming an id nothing defines. Nothing
    # decodes the column, which is what keeps that row readable.
    await achievement_repo.grant(player.id, ["draw_anniversary_pull"])

    assert await achievement_repo.get_earned(player.id) == {
        "draw_anniversary_pull",
    }


async def test_one_players_achievements_are_not_anothers(
    achievement_repo: AchievementRepository,
    make_player,
    player:           Player,
) -> None:
    other = await make_player()

    await achievement_repo.grant(player.id, ["draw_count_1"])
    await achievement_repo.grant(other.id, ["draw_count_2"])

    assert await achievement_repo.get_earned(player.id) == {"draw_count_1"}
    assert await achievement_repo.get_earned(other.id) == {"draw_count_2"}


# ── Reading Rows ──────────────────────────────────────────────────────────────

async def test_the_rows_come_back_oldest_first(
    achievement_repo: AchievementRepository,
    player:           Player,
) -> None:
    # A list reads in the order the player earned it, and
    # `achievement_id` breaks the tie between rows one evaluation
    # wrote in the same instant.
    await achievement_repo.grant(player.id, ["draw_count_2", "draw_count_1"])

    rows = await achievement_repo.get_achievements(player.id)

    assert [row.achievement_id for row in rows] == [
        "draw_count_1", "draw_count_2",
    ]


async def test_the_rows_carry_when_each_was_earned(
    achievement_repo: AchievementRepository,
    player:           Player,
) -> None:
    # Which is why the page reads the rows rather than `get_earned`.
    await achievement_repo.grant(player.id, ["draw_count_1"])

    row = (await achievement_repo.get_achievements(player.id)).pop()

    assert row.earned_at == row.created_at


async def test_a_player_with_no_rows_reads_an_empty_list(
    achievement_repo: AchievementRepository,
    player:           Player,
) -> None:
    assert await achievement_repo.get_achievements(player.id) == []


async def test_one_players_rows_are_not_anothers(
    achievement_repo: AchievementRepository,
    make_player,
    player:           Player,
) -> None:
    other = await make_player()
    await achievement_repo.grant(other.id, ["draw_count_1"])

    assert await achievement_repo.get_achievements(player.id) == []


# ── Removal ───────────────────────────────────────────────────────────────────

async def test_the_repository_offers_no_way_to_revoke_an_achievement(
    achievement_repo: AchievementRepository,
) -> None:
    # An achievement is permanent. `clear` is inherited from the tier
    # for resetting one player in admin tooling and tests, and nothing
    # in the game calls it. A `revoke` appearing here would be a game
    # path, and this is what notices.
    assert not hasattr(achievement_repo, "revoke")
    assert not hasattr(achievement_repo, "remove_achievements")


async def test_clear_removes_one_players_rows(
    achievement_repo: AchievementRepository,
    make_player,
    player:           Player,
) -> None:
    other = await make_player()
    await achievement_repo.grant(player.id, ["draw_count_1"])
    await achievement_repo.grant(other.id, ["draw_count_1"])

    await achievement_repo.clear(player.id)

    assert await achievement_repo.get_earned(player.id) == set()
    assert await achievement_repo.get_earned(other.id) == {"draw_count_1"}


async def _rows(
    session: AsyncSession,
    player:  Player,
) -> list[PlayerAchievement]:
    """
    Every achievement row a player holds, as mapped instances.

    The repository reads the id column rather than the rows, because
    that is all any caller wants, so the one test that asserts on
    `earned_at` reaches the rows itself.
    """
    result = await session.execute(
        select(PlayerAchievement)
        .where(PlayerAchievement.player_id == player.id)
    )
    return list(result.scalars())
