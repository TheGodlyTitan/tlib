from __future__ import annotations
from typing import TYPE_CHECKING

from database.models import BannedPlayer

if TYPE_CHECKING:
    from database.repositories.players import (
        PlayerRepository,
        BanRepository,
    )


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_ban_declares_the_expected_tiers(
    ban_repo: BanRepository,
) -> None:
    # Newest-first, unlike the rest of the players package — a moderation
    # listing wants the recent bans.
    assert ban_repo.PLAYER_KEY == "player_id"
    assert ban_repo.ORDER_BY == ("created_at",)
    assert ban_repo.ORDER_DESC is True
    assert not hasattr(ban_repo, "soft_delete")


def test_bans_are_independent_of_players() -> None:
    # The load-bearing schema property this whole repository rests on: no
    # foreign key to `players`, so a ban outlives the account it was
    # issued against and can precede one entirely.
    assert BannedPlayer.__table__.foreign_keys == set()


# ── Retrieve ──────────────────────────────────────────────────────────────────

async def test_is_banned_is_false_for_an_unbanned_id(
    ban_repo: BanRepository,
) -> None:
    assert await ban_repo.is_banned(123) is False


async def test_is_banned_is_true_for_a_banned_id(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    ban = await make_ban()

    assert await ban_repo.is_banned(ban.player_id) is True


async def test_get_ban_returns_the_record(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    ban = await make_ban(reason="cheating")

    found = await ban_repo.get_ban(ban.player_id)

    assert found is not None
    assert found.reason == "cheating"


async def test_get_ban_is_none_for_an_unbanned_id(
    ban_repo: BanRepository,
) -> None:
    assert await ban_repo.get_ban(123) is None


async def test_banned_at_aliases_created_at(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    ban = await make_ban()

    found = await ban_repo.get_ban(ban.player_id)

    assert found.banned_at == found.created_at


# ── Listing ───────────────────────────────────────────────────────────────────

async def test_get_bans_returns_every_ban(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    first  = await make_ban()
    second = await make_ban()

    found = {ban.player_id for ban in await ban_repo.get_bans()}

    assert found == {first.player_id, second.player_id}


async def test_get_bans_can_be_scoped_to_one_admin(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    mine = await make_ban(banned_by=42)
    await make_ban(banned_by=99)

    found = await ban_repo.get_bans(banned_by=42)

    assert [ban.player_id for ban in found] == [mine.player_id]


async def test_get_bans_respects_the_limit(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    for _ in range(3):
        await make_ban()

    assert len(await ban_repo.get_bans(limit=2)) == 2


async def test_get_banned_ids_returns_the_key_column_only(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    first  = await make_ban()
    second = await make_ban()

    assert await ban_repo.get_banned_ids() == {
        first.player_id, second.player_id
    }


async def test_get_banned_ids_is_empty_when_nobody_is_banned(
    ban_repo: BanRepository,
) -> None:
    assert await ban_repo.get_banned_ids() == set()


# ── Ban ───────────────────────────────────────────────────────────────────────

async def test_ban_creates_the_record(
    ban_repo: BanRepository,
) -> None:
    ban = await ban_repo.ban(555, reason="cheating", banned_by=1)

    assert ban.player_id == 555
    assert ban.reason == "cheating"
    assert ban.banned_by == 1


async def test_ban_works_for_an_id_that_never_registered(
    ban_repo: BanRepository,
    player_repo: PlayerRepository,
) -> None:
    # How a pre-emptive ban works, and only possible because there is no
    # foreign key.
    await ban_repo.ban(777, reason="pre-emptive", banned_by=1)

    assert await ban_repo.is_banned(777) is True
    assert await player_repo.get(777) is None


async def test_re_banning_revises_the_record(
    ban_repo: BanRepository,
) -> None:
    # An admin correcting a reason should not have to unban first.
    await ban_repo.ban(555, reason="first", banned_by=1)

    ban = await ban_repo.ban(555, reason="second", banned_by=2)

    assert ban.reason == "second"
    assert ban.banned_by == 2


async def test_re_banning_does_not_duplicate_the_row(
    ban_repo: BanRepository,
) -> None:
    await ban_repo.ban(555, reason="first", banned_by=1)
    await ban_repo.ban(555, reason="second", banned_by=1)

    assert await ban_repo.count_bans() == 1


async def test_a_revised_ban_reads_back_fresh(
    ban_repo: BanRepository,
) -> None:
    # The identity-map trap again: the upsert's own RETURNING would hand
    # back the instance already in the session, still saying "first".
    await ban_repo.ban(555, reason="first", banned_by=1)
    await ban_repo.ban(555, reason="second", banned_by=1)

    assert (await ban_repo.get_ban(555)).reason == "second"


# ── Unban ─────────────────────────────────────────────────────────────────────

async def test_unban_removes_the_record(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    ban = await make_ban()

    assert await ban_repo.unban(ban.player_id) is True
    assert await ban_repo.is_banned(ban.player_id) is False


async def test_unban_reports_when_there_was_no_ban(
    ban_repo: BanRepository,
) -> None:
    # So a caller can tell "unbanned" from "was never banned" without a
    # read first.
    assert await ban_repo.unban(123) is False


async def test_unban_leaves_other_bans_alone(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    lifted = await make_ban()
    kept   = await make_ban()

    await ban_repo.unban(lifted.player_id)

    assert await ban_repo.is_banned(kept.player_id) is True


async def test_an_id_can_be_banned_again_after_an_unban(
    ban_repo: BanRepository,
) -> None:
    await ban_repo.ban(555, reason="first", banned_by=1)
    await ban_repo.unban(555)

    ban = await ban_repo.ban(555, reason="again", banned_by=1)

    assert ban.reason == "again"


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_count_bans_counts_every_ban(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    await make_ban()
    await make_ban()

    assert await ban_repo.count_bans() == 2


async def test_count_bans_can_be_scoped_to_one_admin(
    ban_repo: BanRepository,
    make_ban,
) -> None:
    await make_ban(banned_by=42)
    await make_ban(banned_by=99)

    assert await ban_repo.count_bans(banned_by=42) == 1


async def test_count_bans_is_zero_when_nobody_is_banned(
    ban_repo: BanRepository,
) -> None:
    assert await ban_repo.count_bans() == 0
