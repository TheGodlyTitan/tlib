from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    UTC,
)

import pytest
from sqlalchemy.exc import IntegrityError

from database.models import PlayerLevel
from api.leveling import calculate_level

if TYPE_CHECKING:
    from database.repositories.players import LevelRepository


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_level_declares_the_expected_tiers(
    level_repo: LevelRepository,
) -> None:
    assert level_repo.PLAYER_KEY == "player_id"
    assert level_repo._primary_key == ["player_id"]
    assert not hasattr(level_repo, "soft_delete")


def test_level_is_neither_stored_nor_derived_here(
    level_repo: LevelRepository,
) -> None:
    # Not a column and not a property: a level is what `api.leveling`
    # says a total of XP is worth, so the only way to place a player at
    # one is to place their XP there — hence no `set_level`. If either
    # ever comes back, this fails and the repository needs revisiting.
    columns = {column.name for column in PlayerLevel.__table__.columns}

    assert "level" not in columns
    assert not hasattr(PlayerLevel, "level")
    assert not hasattr(level_repo, "set_level")


# ── Retrieve ──────────────────────────────────────────────────────────────────

async def test_get_xp_is_zero_for_a_player_with_no_record(
    level_repo: LevelRepository,
    player,
) -> None:
    assert await level_repo.get_xp(player.id) == 0


async def test_get_level_is_none_for_a_player_with_no_record(
    level_repo: LevelRepository,
    player,
) -> None:
    assert await level_repo.get_level(player.id) is None


async def test_get_level_returns_the_record(
    level_repo: LevelRepository,
    make_level,
    player,
) -> None:
    await make_level(total_xp=250)

    level = await level_repo.get_level(player.id)

    assert level is not None
    assert level.total_xp == 250


async def test_get_level_is_scoped_to_the_player(
    level_repo: LevelRepository,
    make_level,
    make_player,
) -> None:
    other = await make_player()
    await make_level(player_id=other.id, total_xp=999)

    assert await level_repo.get_level(other.id) is not None


# ── Grant XP ──────────────────────────────────────────────────────────────────

async def test_add_xp_creates_the_record(
    level_repo: LevelRepository,
    player,
) -> None:
    # An upsert, not a bare UPDATE: a player with no record yet must earn
    # the XP rather than have it silently match no rows.
    assert await level_repo.add_xp(player.id, 100) == 100
    assert await level_repo.get_xp(player.id) == 100


async def test_add_xp_accumulates(
    level_repo: LevelRepository,
    player,
) -> None:
    await level_repo.add_xp(player.id, 100)

    assert await level_repo.add_xp(player.id, 50) == 150


async def test_add_xp_returns_the_total_not_a_stale_row(
    level_repo: LevelRepository,
    make_level,
    player,
) -> None:
    # The identity-map trap: with the row already loaded into the session,
    # RETURNING the entity — or a plain re-read — would hand back 10.
    await make_level(total_xp=10)

    assert await level_repo.add_xp(player.id, 40) == 50


async def test_get_level_re_reads_after_an_upsert(
    level_repo: LevelRepository,
    make_level,
    player,
) -> None:
    # `_fetch_fresh`'s populate_existing is what makes the held reference
    # agree with the database.
    row = await make_level(total_xp=10)
    await level_repo.add_xp(player.id, 40)

    fresh = await level_repo.get_level(player.id)

    assert fresh.total_xp == 50
    assert row.total_xp == 50


async def test_add_xp_rejects_an_unregistered_id(
    level_repo: LevelRepository,
) -> None:
    with pytest.raises(IntegrityError):
        await level_repo.add_xp(999_999_999, 10)


# ── Set XP ────────────────────────────────────────────────────────────────────

async def test_set_xp_creates_the_record_at_the_exact_value(
    level_repo: LevelRepository,
    player,
) -> None:
    assert await level_repo.set_xp(player.id, 500) == 500


async def test_set_xp_overwrites_an_existing_total(
    level_repo: LevelRepository,
    make_level,
    player,
) -> None:
    await make_level(total_xp=9_000)

    assert await level_repo.set_xp(player.id, 10) == 10


async def test_set_xp_rejects_a_negative_total(
    level_repo: LevelRepository,
    player,
) -> None:
    with pytest.raises(IntegrityError):
        await level_repo.set_xp(player.id, -1)


# ── The Total A Level Resolves From ───────────────────────────────────────────

async def test_the_level_follows_the_xp(
    level_repo: LevelRepository,
    player,
) -> None:
    # Setting XP sets the level with it — that is the point of storing
    # only one of the two. Resolving the total is `api.leveling`'s, so
    # what this holds is that the total handed to it round-trips.
    await level_repo.set_xp(player.id, 10_000)

    record = await level_repo.get_level(player.id)

    assert record.total_xp == 10_000
    assert calculate_level(record.total_xp) > 1


async def test_a_new_record_starts_at_level_one(
    level_repo: LevelRepository,
    player,
) -> None:
    await level_repo.set_xp(player.id, 0)

    record = await level_repo.get_level(player.id)

    assert calculate_level(record.total_xp) == 1


# ── Level Up ──────────────────────────────────────────────────────────────────

async def test_mark_level_up_stamps_the_timestamp(
    level_repo: LevelRepository,
    make_level,
    player,
) -> None:
    await make_level()

    await level_repo.mark_level_up(player.id)

    assert (await level_repo.get_level(player.id)).last_level_up is not None


async def test_mark_level_up_accepts_an_explicit_time(
    level_repo: LevelRepository,
    make_level,
    player,
) -> None:
    await make_level()
    when = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

    await level_repo.mark_level_up(player.id, at=when)

    assert (await level_repo.get_level(player.id)).last_level_up == when


async def test_mark_level_up_does_not_create_a_missing_record(
    level_repo: LevelRepository,
    player,
) -> None:
    # A level-up presupposes the XP that caused it, so there is nothing
    # sensible to record against a player with no record at all.
    await level_repo.mark_level_up(player.id)

    assert await level_repo.get_level(player.id) is None


# ── Leaderboard ───────────────────────────────────────────────────────────────

async def test_get_top_orders_by_xp_descending(
    level_repo: LevelRepository,
    make_level,
    make_player,
    player,
) -> None:
    middle = await make_level(total_xp=500)
    low    = await make_level(player_id=(await make_player()).id, total_xp=100)
    high   = await make_level(player_id=(await make_player()).id, total_xp=900)

    top = await level_repo.get_top()

    assert [row.player_id for row in top] == [
        high.player_id, middle.player_id, low.player_id
    ]


async def test_get_top_respects_the_limit(
    level_repo: LevelRepository,
    make_level,
    make_player,
) -> None:
    for xp in (100, 200, 300):
        await make_level(player_id=(await make_player()).id, total_xp=xp)

    assert len(await level_repo.get_top(limit=2)) == 2


async def test_get_top_is_empty_when_nobody_has_a_record(
    level_repo: LevelRepository,
) -> None:
    assert await level_repo.get_top() == []


# ── Clear ─────────────────────────────────────────────────────────────────────

async def test_clear_removes_the_players_record(
    level_repo: LevelRepository,
    make_level,
    player,
) -> None:
    await make_level(total_xp=100)

    await level_repo.clear(player.id)

    assert await level_repo.get_level(player.id) is None
