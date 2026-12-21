from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import fields
from datetime import (
    timedelta,
    datetime,
    UTC,
)

from api.profiles import PlayerProfile
from api.accounts import AccountStatus
from lib.enums import (
    Currency,
    Setting,
)
from api.leveling import xp_for_next_level
from database.repositories import (
    DrawHistoryRepository,
    BalanceRepository,
    SettingRepository,
    LevelRepository,
    VisitRepository,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from database.types import AsyncSession
    from database.models import CardCopy
    from api.profiles import ProfileService
    from api.accounts import AccountService
    from .conftest import FakeUser


# ── Availability ──────────────────────────────────────────────────────────────

async def test_load_reports_an_unregistered_id_as_unavailable(
    service: ProfileService,
    other:   FakeUser,
) -> None:
    profile = await service.load(other.id)

    assert profile.status is AccountStatus.NONE
    assert profile.is_available is False


async def test_load_zeroes_every_figure_for_an_unregistered_id(
    service: ProfileService,
    other:   FakeUser,
) -> None:
    profile = await service.load(other.id)

    assert profile.registered_at is None
    assert profile.balances is None
    assert profile.copies == 0
    assert profile.distinct_cards == 0
    assert profile.draws == 0


async def test_load_reports_a_deleted_player_as_unavailable(
    service:  ProfileService,
    accounts: AccountService,
    user:     FakeUser,
) -> None:
    await accounts.register(user.id, {})
    await accounts.unregister(user.id)

    profile = await service.load(user.id)

    assert profile.status is AccountStatus.DELETED
    assert profile.is_available is False


async def test_load_reports_a_banned_player_as_unavailable(
    service:  ProfileService,
    accounts: AccountService,
    user:     FakeUser,
) -> None:
    await accounts.register(user.id, {})
    await accounts.ban(user.id, banned_by=1, reason="cheating")

    profile = await service.load(user.id)

    assert profile.status is AccountStatus.BANNED
    assert profile.is_available is False


async def test_load_reports_a_registered_player_as_available(
    service:    ProfileService,
    registered: int,
) -> None:
    profile = await service.load(registered)

    assert profile.status is AccountStatus.ACTIVE
    assert profile.is_available is True
    assert profile.registered_at is not None


# ── Privacy ───────────────────────────────────────────────────────────────────

def test_the_profile_snapshot_has_no_pity_field() -> None:
    """
    Pity is absent from the type, not filtered by the embed.

    The owner's decision is that no player sees the counter, their own
    included, and that the draw system is not advertised as existing. A
    field the embed declines to render would satisfy today's embed and
    leak the moment a later page read it, so the guarantee lives in the
    snapshot: there is nowhere to put the value.
    """
    names = {field.name for field in fields(PlayerProfile)}

    assert "pity" not in names


def test_the_profile_snapshot_has_no_ban_fields() -> None:
    """
    A ban is a moderator's business and stays in `admin`'s record.

    Same reasoning as the pity field above: absence from the type is
    what makes a leak impossible rather than merely unlikely.
    """
    names = {field.name for field in fields(PlayerProfile)}

    assert not names & {"ban_reason", "banned_by", "banned_at"}


# ── Progress ──────────────────────────────────────────────────────────────────

async def test_load_derives_the_level_from_total_xp(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
) -> None:
    levels = LevelRepository(session)
    await levels.add_xp(registered, xp_for_next_level(1))

    profile = await service.load(registered)

    assert profile.level == 2


async def test_load_carries_no_xp_figure_at_all(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
) -> None:
    # XP is private to the player who earned it, and a profile is a
    # page anybody can open against anybody. The guarantee is the
    # absence of the field rather than a branch that hides it, so
    # this asserts the shape of the type and not a rendered value.
    levels = LevelRepository(session)
    await levels.add_xp(registered, xp_for_next_level(1) + 40)

    profile = await service.load(registered)

    for field in ("xp", "xp_into_level", "xp_to_next"):
        assert not hasattr(profile, field)


async def test_load_reports_level_one_for_a_player_who_has_earned_nothing(
    service:    ProfileService,
    registered: int,
) -> None:
    profile = await service.load(registered)

    assert profile.level == 1


# ── Balances ──────────────────────────────────────────────────────────────────

async def test_load_returns_what_the_player_holds_in_each_currency(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
) -> None:
    balances = BalanceRepository(session)
    await balances.add_balance(registered, Currency.COIN, 250)

    profile = await service.load(registered)

    assert profile.balances[Currency.COIN] == 250


async def test_load_zero_fills_a_currency_the_player_holds_no_row_for(
    service:    ProfileService,
    registered: int,
) -> None:
    """
    Balance rows arrive lazily, on the first write that needs one.

    A player who has never earned anything holds no row at all, so the
    snapshot leans on `get_balances` zero-filling every member rather
    than the embed defaulting a missing key. Both would render the same
    today; only one keeps the mapping safe to index.
    """
    profile = await service.load(registered)

    assert profile.balances is not None
    assert set(profile.balances) == set(Currency)
    assert all(amount == 0 for amount in profile.balances.values())


# ── Collection ────────────────────────────────────────────────────────────────

async def test_load_counts_copies_and_the_distinct_cards_they_cover(
    service:    ProfileService,
    registered: int,
    make_copy:  Callable[..., Awaitable[CardCopy]],
) -> None:
    await make_copy(registered, index=0)
    await make_copy(registered, index=0)
    await make_copy(registered, index=1)

    profile = await service.load(registered)

    assert profile.copies == 3
    assert profile.distinct_cards == 2


async def test_load_counts_only_the_targets_own_copies(
    service:    ProfileService,
    accounts:   AccountService,
    registered: int,
    other:      FakeUser,
    make_copy:  Callable[..., Awaitable[CardCopy]],
) -> None:
    await accounts.register(other.id, {})
    await make_copy(registered, index=0)
    await make_copy(other.id, index=1)

    profile = await service.load(registered)

    assert profile.copies == 1
    assert profile.distinct_cards == 1


# ── Activity ──────────────────────────────────────────────────────────────────

async def test_load_counts_draws_and_carries_the_last_one(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
    catalog:    dict,
    make_copy:  Callable[..., Awaitable[CardCopy]],
) -> None:
    copy    = await make_copy(registered, index=0)
    card    = catalog["cards"][0]
    print_  = catalog["prints"][0]
    history = DrawHistoryRepository(session)

    await history.record(
        player_id = registered,
        print_id  = print_.id,
        card_id   = card.id,
        copy_id   = copy.id,
        pool_id   = "drawpool",
    )
    last = await history.record(
        player_id = registered,
        print_id  = print_.id,
        card_id   = card.id,
        copy_id   = copy.id,
        pool_id   = "drawpool",
    )

    profile = await service.load(registered)

    assert profile.draws == 2
    assert profile.last_draw_at == last.drawn_at


async def test_load_reports_no_last_draw_for_a_player_who_never_drew(
    service:    ProfileService,
    registered: int,
) -> None:
    profile = await service.load(registered)

    assert profile.draws == 0
    assert profile.last_draw_at is None


# ── Visitors ──────────────────────────────────────────────────────────────────

async def test_load_counts_the_viewer_as_a_visitor(
    service:    ProfileService,
    registered: int,
    other:      FakeUser,
) -> None:
    profile = await service.load(registered, visited_by=other.id)

    assert profile.visitors == 1


async def test_load_counts_a_viewer_who_looks_twice_in_a_day_once(
    service:    ProfileService,
    registered: int,
    other:      FakeUser,
) -> None:
    await service.load(registered, visited_by=other.id)
    profile = await service.load(registered, visited_by=other.id)

    assert profile.visitors == 1


async def test_load_counts_two_viewers_separately(
    service:    ProfileService,
    registered: int,
    other:      FakeUser,
) -> None:
    third_id = 700_003

    await service.load(registered, visited_by=other.id)
    profile = await service.load(registered, visited_by=third_id)

    assert profile.visitors == 2


async def test_load_does_not_count_the_owner_looking_at_their_own_profile(
    service:    ProfileService,
    registered: int,
) -> None:
    """
    A player refreshing their own profile is not a visitor.

    The figure is "how many other players looked", so counting the
    owner would put a 1 on the footer of a profile nobody opened.
    """
    profile = await service.load(registered, visited_by=registered)

    assert profile.visitors == 0


async def test_load_counts_visitors_from_today_only(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
    other:      FakeUser,
) -> None:
    visits    = VisitRepository(session)
    yesterday = datetime.now(UTC).date() - timedelta(days=1)

    await visits.record_visit(registered, other.id, on=yesterday)

    profile = await service.load(registered)

    assert profile.visitors == 0


async def test_load_records_no_visit_for_an_unavailable_profile(
    service:    ProfileService,
    session:    AsyncSession,
    accounts:   AccountService,
    user:       FakeUser,
    other:      FakeUser,
) -> None:
    """
    A banned target's row would have nowhere to hang.

    The early return runs before the write, which is what keeps
    `profile_visits` free of rows for profiles nobody can be shown.
    """
    await accounts.register(user.id, {})
    await accounts.ban(user.id, banned_by=1, reason="cheating")

    await service.load(user.id, visited_by=other.id)

    visits = VisitRepository(session)
    assert await visits.count_for(user.id) == 0


# ── Privacy ───────────────────────────────────────────────────────────────────

async def test_load_hides_a_private_profile_from_a_visitor(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
    other:      FakeUser,
) -> None:
    await SettingRepository(session).set_setting(
        registered, Setting.PUBLIC_PROFILE, False,
    )

    profile = await service.load(registered, visited_by=other.id)

    assert profile.is_private is True
    assert profile.is_available is False


async def test_a_private_profile_reads_like_an_unavailable_one(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
    other:      FakeUser,
) -> None:
    """
    Nothing a visitor is shown tells them which refusal they got.

    A profile its owner closed and one that never existed carry the
    same zeroes, so `/profile` cannot be used to find out whether an
    ID is registered, deleted, banned or private.
    """
    await SettingRepository(session).set_setting(
        registered, Setting.PUBLIC_PROFILE, False,
    )

    profile = await service.load(registered, visited_by=other.id)

    assert profile.registered_at is None
    assert profile.balances is None
    assert profile.copies == 0
    assert profile.distinct_cards == 0
    assert profile.draws == 0
    assert profile.visitors == 0


async def test_load_shows_a_private_profile_to_its_owner(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
) -> None:
    # The setting is about other players, and the owner is never one.
    await SettingRepository(session).set_setting(
        registered, Setting.PUBLIC_PROFILE, False,
    )

    profile = await service.load(registered, visited_by=registered)

    assert profile.is_private is False
    assert profile.is_available is True


async def test_load_records_no_visit_for_a_private_profile(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
    other:      FakeUser,
) -> None:
    await SettingRepository(session).set_setting(
        registered, Setting.PUBLIC_PROFILE, False,
    )

    await service.load(registered, visited_by=other.id)

    assert await VisitRepository(session).count_for(registered) == 0


async def test_load_records_no_visit_while_view_counts_are_off(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
    other:      FakeUser,
) -> None:
    await SettingRepository(session).set_setting(
        registered, Setting.PUBLIC_VIEWS, False,
    )

    profile = await service.load(registered, visited_by=other.id)

    assert profile.visitors == 0
    assert await VisitRepository(session).count_for(registered) == 0


async def test_view_counts_off_still_shows_the_profile(
    service:    ProfileService,
    session:    AsyncSession,
    registered: int,
    other:      FakeUser,
) -> None:
    # The two profile settings are independent: one hides the page,
    # the other only stops the tally.
    await SettingRepository(session).set_setting(
        registered, Setting.PUBLIC_VIEWS, False,
    )

    profile = await service.load(registered, visited_by=other.id)

    assert profile.is_available is True
