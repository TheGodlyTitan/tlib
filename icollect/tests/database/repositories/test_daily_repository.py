from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from database.repositories.players import DailyRepository

if TYPE_CHECKING:
    from database.types import AsyncSession
    from database.models import Player
    from ..conftest import Make


# Adding a row whose primary key is already in the session's identity
# map trips a SAWarning before the flush reaches the database. The
# IntegrityError that follows is the behaviour under test; the warning
# is noise from how the test provokes it.
_IDENTITY_WARNING = "ignore::sqlalchemy.exc.SAWarning"


@pytest.fixture
def daily_repo(session: AsyncSession) -> DailyRepository:
    """
    A DailyRepository bound to the test session.

    Here rather than in the suite's conftest, where every other
    repository fixture lives, because nothing else reads a claim yet.
    """
    return DailyRepository(session)


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_dailies_declares_the_expected_tiers(
    daily_repo: DailyRepository,
) -> None:
    assert daily_repo.PLAYER_KEY == "player_id"
    assert daily_repo._primary_key == ["player_id", "claimed_on"]
    assert not hasattr(daily_repo, "soft_delete")


# ── Recording ─────────────────────────────────────────────────────────────────

async def test_a_recorded_claim_comes_back_with_its_streak(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    await daily_repo.record_claim(player.id, on=date(2026, 3, 5), streak=4)

    claim = await daily_repo.get_latest(player.id)
    assert claim is not None
    assert claim.claimed_on == date(2026, 3, 5)
    assert claim.streak == 4


@pytest.mark.filterwarnings(_IDENTITY_WARNING)
async def test_a_second_claim_for_the_same_day_is_refused(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    # The primary key is what guarantees one payment per day, because
    # two overlapping sessions can both read "no claim today" and both
    # go on to insert.
    await daily_repo.record_claim(player.id, on=date(2026, 3, 5), streak=1)

    with pytest.raises(IntegrityError):
        await daily_repo.record_claim(player.id, on=date(2026, 3, 5), streak=1)


async def test_a_claim_for_an_unregistered_player_is_rejected(
    daily_repo: DailyRepository,
) -> None:
    with pytest.raises(IntegrityError):
        await daily_repo.record_claim(999, on=date(2026, 3, 5), streak=1)


# ── The Latest Claim ──────────────────────────────────────────────────────────

async def test_the_latest_claim_is_the_one_in_the_later_month(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    await daily_repo.record_claim(player.id, on=date(2026, 3, 28), streak=9)
    await daily_repo.record_claim(player.id, on=date(2026, 4, 2), streak=1)

    claim = await daily_repo.get_latest(player.id)
    assert claim is not None
    assert claim.claimed_on == date(2026, 4, 2)


async def test_a_player_who_never_claimed_has_no_latest_claim(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    assert await daily_repo.get_latest(player.id) is None


# ── A Span Of Days ────────────────────────────────────────────────────────────

async def test_a_month_range_excludes_the_months_either_side(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    await daily_repo.record_claim(player.id, on=date(2026, 2, 28), streak=1)
    await daily_repo.record_claim(player.id, on=date(2026, 3, 1), streak=2)
    await daily_repo.record_claim(player.id, on=date(2026, 3, 31), streak=1)
    await daily_repo.record_claim(player.id, on=date(2026, 4, 1), streak=2)

    claims = await daily_repo.get_claims_between(
        player.id,
        start = date(2026, 3, 1),
        end   = date(2026, 3, 31),
    )

    assert [claim.claimed_on for claim in claims] == [
        date(2026, 3, 31),
        date(2026, 3, 1),
    ]


async def test_a_span_holds_only_the_asking_players_claims(
    daily_repo:  DailyRepository,
    player:      Player,
    make_player: Make[Player],
) -> None:
    other = await make_player()
    await daily_repo.record_claim(player.id, on=date(2026, 3, 5), streak=1)
    await daily_repo.record_claim(other.id, on=date(2026, 3, 6), streak=1)

    claims = await daily_repo.get_claims_between(
        player.id,
        start = date(2026, 3, 1),
        end   = date(2026, 3, 31),
    )

    assert [claim.claimed_on for claim in claims] == [date(2026, 3, 5)]


# ── The Lifetime Count ────────────────────────────────────────────────────────

async def test_a_player_with_no_claims_counts_zero(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    assert await daily_repo.count_for(player.id) == 0


async def test_every_claim_a_player_made_is_counted(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    await daily_repo.record_claim(player.id, on=date(2026, 2, 28), streak=1)
    await daily_repo.record_claim(player.id, on=date(2026, 3, 1), streak=2)

    assert await daily_repo.count_for(player.id) == 2


# ── The Longest Streak ────────────────────────────────────────────────────────

async def test_a_player_with_no_claims_has_no_longest_streak(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    # `MAX` over no rows is NULL, which the coalesce turns into the
    # zero the board renders.
    assert await daily_repo.get_longest_streak(player.id) == 0


async def test_the_longest_streak_survives_a_run_that_ended(
    daily_repo: DailyRepository,
    player:     Player,
) -> None:
    # The run of nine was broken and the player is on day two of a new
    # one. The record is the nine, not the latest row.
    await daily_repo.record_claim(player.id, on=date(2026, 3, 5), streak=9)
    await daily_repo.record_claim(player.id, on=date(2026, 3, 20), streak=1)
    await daily_repo.record_claim(player.id, on=date(2026, 3, 21), streak=2)

    assert await daily_repo.get_longest_streak(player.id) == 9


async def test_the_longest_streak_is_only_the_asking_players(
    daily_repo:  DailyRepository,
    player:      Player,
    make_player: Make[Player],
) -> None:
    other = await make_player()
    await daily_repo.record_claim(player.id, on=date(2026, 3, 5), streak=3)
    await daily_repo.record_claim(other.id, on=date(2026, 3, 5), streak=80)

    assert await daily_repo.get_longest_streak(player.id) == 3
