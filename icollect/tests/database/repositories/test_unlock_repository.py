from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError

from lib.enums import Unlock

if TYPE_CHECKING:
    from database.models import Player
    from database.repositories.players import UnlockRepository


def _unlocks(rows) -> list[Unlock]:
    """
    The `unlock` of every row, in the order returned.

    An unlock row has no `id`, so `helpers.ids` cannot read it, and
    ordering is half of what `get_unlocks` promises — a set would
    throw it away.
    """
    return [row.unlock for row in rows]


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_unlocks_declares_the_expected_tiers(
    unlock_repo: UnlockRepository,
) -> None:
    assert unlock_repo.PLAYER_KEY == "player_id"
    assert unlock_repo._primary_key == ["player_id", "unlock"]
    assert unlock_repo.ORDER_BY == ("created_at", "unlock")
    assert not hasattr(unlock_repo, "soft_delete")


# ── Granting ──────────────────────────────────────────────────────────────────

async def test_a_grant_records_each_unlock(
    unlock_repo: UnlockRepository,
    player:      Player,
) -> None:
    await unlock_repo.grant(player.id, [Unlock.WISHLIST, Unlock.LOTTERY])

    assert await unlock_repo.get_earned(player.id) == {
        Unlock.WISHLIST,
        Unlock.LOTTERY,
    }


async def test_an_empty_grant_writes_nothing(
    unlock_repo: UnlockRepository,
    player:      Player,
) -> None:
    await unlock_repo.grant(player.id, [])

    assert await unlock_repo.get_earned(player.id) == set()


async def test_granting_the_same_unlock_twice_is_not_an_error(
    unlock_repo: UnlockRepository,
    player:      Player,
) -> None:
    # The reconcile runs on every read of the level page, so a repeat
    # grant is the ordinary case rather than a mistake. `DO NOTHING`
    # rather than an upsert, so this cannot raise and cannot move the
    # timestamp either — see the next test.
    await unlock_repo.grant(player.id, [Unlock.WISHLIST])
    await unlock_repo.grant(player.id, [Unlock.WISHLIST, Unlock.TRADING])

    assert await unlock_repo.get_earned(player.id) == {
        Unlock.WISHLIST,
        Unlock.TRADING,
    }


async def test_a_repeat_grant_keeps_the_original_timestamp(
    unlock_repo: UnlockRepository,
    session,
    player:      Player,
) -> None:
    await unlock_repo.grant(player.id, [Unlock.WISHLIST])
    await session.flush()
    earned_at = (await unlock_repo.get_unlocks(player.id))[0].unlocked_at

    await unlock_repo.grant(player.id, [Unlock.WISHLIST])
    await session.flush()

    # `unlocked_at` is the only record of when a feature was earned.
    # An upsert here would reset it on every page view.
    rows = await unlock_repo.get_unlocks(player.id)

    assert rows[0].unlocked_at == earned_at


async def test_an_unlock_for_an_unregistered_player_is_rejected(
    unlock_repo: UnlockRepository,
) -> None:
    # The foreign key is the guarantee that a lazily-written row is
    # still only written for a demand a real account made. The insert
    # is executed rather than queued, so it raises here and not at the
    # flush.
    with pytest.raises(IntegrityError):
        await unlock_repo.grant(999_999_999, [Unlock.WISHLIST])


# ── Reading ───────────────────────────────────────────────────────────────────

async def test_a_player_with_no_rows_has_earned_nothing(
    unlock_repo: UnlockRepository,
    player:      Player,
) -> None:
    assert await unlock_repo.get_earned(player.id) == set()
    assert await unlock_repo.get_unlocks(player.id) == []


async def test_unlocks_granted_together_read_back_in_name_order(
    unlock_repo: UnlockRepository,
    player:      Player,
) -> None:
    # One reconcile writes several rows in the same instant, so
    # `created_at` alone would order them arbitrarily between renders.
    # `unlock` is the tiebreaker that makes the list stable.
    await unlock_repo.grant(
        player.id,
        [Unlock.TRADING, Unlock.LOTTERY, Unlock.WISHLIST],
    )

    assert _unlocks(await unlock_repo.get_unlocks(player.id)) == [
        Unlock.LOTTERY,
        Unlock.TRADING,
        Unlock.WISHLIST,
    ]


async def test_one_players_unlocks_are_not_anothers(
    unlock_repo: UnlockRepository,
    make_player,
    player:      Player,
) -> None:
    other = await make_player()

    await unlock_repo.grant(player.id, [Unlock.WISHLIST])
    await unlock_repo.grant(other.id, [Unlock.LOTTERY])

    assert await unlock_repo.get_earned(player.id) == {Unlock.WISHLIST}
    assert await unlock_repo.get_earned(other.id) == {Unlock.LOTTERY}


# ── Removal ───────────────────────────────────────────────────────────────────

async def test_the_repository_offers_no_way_to_revoke_an_unlock(
    unlock_repo: UnlockRepository,
) -> None:
    # An unlock is permanent. `clear` is inherited from the tier for
    # resetting one player in admin tooling and tests, and nothing in
    # the game calls it — but a `revoke` or `remove_unlocks` appearing
    # here would be a game path, and this is what notices.
    assert not hasattr(unlock_repo, "revoke")
    assert not hasattr(unlock_repo, "remove_unlocks")


async def test_clear_removes_one_players_rows(
    unlock_repo: UnlockRepository,
    make_player,
    player:      Player,
) -> None:
    other = await make_player()
    await unlock_repo.grant(player.id, [Unlock.WISHLIST])
    await unlock_repo.grant(other.id, [Unlock.WISHLIST])

    await unlock_repo.clear(player.id)

    assert await unlock_repo.get_earned(player.id) == set()
    assert await unlock_repo.get_earned(other.id) == {Unlock.WISHLIST}
