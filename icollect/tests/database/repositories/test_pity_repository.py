from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError

if TYPE_CHECKING:
    from database.repositories.players import PityRepository


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_pity_declares_the_expected_tiers(
    pity_repo: PityRepository,
) -> None:
    assert pity_repo.PLAYER_KEY == "player_id"
    assert pity_repo._primary_key == ["player_id"]
    assert not hasattr(pity_repo, "soft_delete")


# ── Retrieve ──────────────────────────────────────────────────────────────────

async def test_get_pity_is_zero_for_a_player_with_no_record(
    pity_repo: PityRepository,
    player,
) -> None:
    # A missing row is a streak of zero — which is why `reset_pity` has
    # nothing to upsert.
    assert await pity_repo.get_pity(player.id) == 0


async def test_get_pity_returns_the_count(
    pity_repo: PityRepository,
    make_pity,
    player,
) -> None:
    await make_pity(count=3)

    assert await pity_repo.get_pity(player.id) == 3


async def test_get_counter_is_none_for_a_player_with_no_record(
    pity_repo: PityRepository,
    player,
) -> None:
    assert await pity_repo.get_counter(player.id) is None


async def test_get_counter_returns_the_record(
    pity_repo: PityRepository,
    make_pity,
    player,
) -> None:
    await make_pity(count=2)

    counter = await pity_repo.get_counter(player.id)

    assert counter is not None
    assert counter.count == 2


async def test_pity_is_scoped_to_the_player(
    pity_repo: PityRepository,
    make_pity,
    make_player,
    player,
) -> None:
    other = await make_player()
    await make_pity(count=5)
    await make_pity(player_id=other.id, count=1)

    assert await pity_repo.get_pity(player.id) == 5
    assert await pity_repo.get_pity(other.id) == 1


# ── Increment ─────────────────────────────────────────────────────────────────

async def test_increment_creates_the_record(
    pity_repo: PityRepository,
    player,
) -> None:
    assert await pity_repo.increment_pity(player.id) == 1
    assert await pity_repo.get_pity(player.id) == 1


async def test_increment_advances_an_existing_streak(
    pity_repo: PityRepository,
    make_pity,
    player,
) -> None:
    await make_pity(count=4)

    assert await pity_repo.increment_pity(player.id) == 5


async def test_increment_returns_the_new_count_each_time(
    pity_repo: PityRepository,
    player,
) -> None:
    # One round trip per draw: the count comes back from the write rather
    # than from a following read.
    counts = [await pity_repo.increment_pity(player.id) for _ in range(3)]

    assert counts == [1, 2, 3]


async def test_increment_accepts_a_larger_step(
    pity_repo: PityRepository,
    player,
) -> None:
    assert await pity_repo.increment_pity(player.id, amount=3) == 3


async def test_increment_rejects_an_unregistered_id(
    pity_repo: PityRepository,
) -> None:
    with pytest.raises(IntegrityError):
        await pity_repo.increment_pity(999_999_999)


# ── Reset ─────────────────────────────────────────────────────────────────────

async def test_reset_zeroes_the_streak(
    pity_repo: PityRepository,
    make_pity,
    player,
) -> None:
    await make_pity(count=7)

    await pity_repo.reset_pity(player.id)

    assert await pity_repo.get_pity(player.id) == 0


async def test_reset_creates_no_record_for_a_player_without_one(
    pity_repo: PityRepository,
    player,
) -> None:
    # They are already at zero, and a row saying so carries no
    # information.
    await pity_repo.reset_pity(player.id)

    assert await pity_repo.get_counter(player.id) is None


async def test_reset_leaves_other_players_alone(
    pity_repo: PityRepository,
    make_pity,
    make_player,
    player,
) -> None:
    other = await make_player()
    await make_pity(count=5)
    await make_pity(player_id=other.id, count=5)

    await pity_repo.reset_pity(player.id)

    assert await pity_repo.get_pity(other.id) == 5


async def test_a_streak_can_resume_after_a_reset(
    pity_repo: PityRepository,
    make_pity,
    player,
) -> None:
    await make_pity(count=3)
    await pity_repo.reset_pity(player.id)

    assert await pity_repo.increment_pity(player.id) == 1


# ── Set ───────────────────────────────────────────────────────────────────────

async def test_set_pity_creates_the_record_at_the_exact_count(
    pity_repo: PityRepository,
    player,
) -> None:
    assert await pity_repo.set_pity(player.id, 9) == 9


async def test_set_pity_overwrites_an_existing_count(
    pity_repo: PityRepository,
    make_pity,
    player,
) -> None:
    await make_pity(count=2)

    assert await pity_repo.set_pity(player.id, 9) == 9


# ── Clear ─────────────────────────────────────────────────────────────────────

async def test_clear_removes_the_players_record(
    pity_repo: PityRepository,
    make_pity,
    player,
) -> None:
    await make_pity(count=5)

    await pity_repo.clear(player.id)

    assert await pity_repo.get_counter(player.id) is None
    assert await pity_repo.get_pity(player.id) == 0
