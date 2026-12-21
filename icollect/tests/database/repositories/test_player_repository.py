from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    timedelta,
    UTC,
)

import pytest
from sqlalchemy.exc import IntegrityError

from database.models import Player
from lib.enums import Currency

from ..helpers import ids
from ..contracts import (
    SoftDeleteContract,
    HardDeleteContract,
    RelationContract,
    CreateContract,
    CountContract,
    ReadContract,
)

if TYPE_CHECKING:
    from database.repositories.players import (
        BalanceRepository,
        PlayerRepository,
        LevelRepository,
        PityRepository,
    )


# A Discord snowflake, not a slug — every contract default has to be
# retyped as an int for this repository.
MISSING_ID = 999_999_999_999


# ── Lifecycle ─────────────────────────────────────────────────────────────────

class TestPlayerLifecycle(
    CreateContract,
    ReadContract,
    SoftDeleteContract,
    HardDeleteContract,
    CountContract,
    RelationContract,
):
    """
    PlayerRepository against the shared repository contracts.

    No `SearchContract` — a player has no text of its own to search, so the
    repository does not compose `SearchableRepository`.

    No `UpdateContract` either, and that one is worth stating: `update` is
    inherited and works, but `Player` carries no mutable column for the
    contract to write. Its four columns are an immutable Discord ID and
    three timestamps the database manages.
    `test_a_player_has_no_column_update_could_write` pins that, so adding a
    mutable column to `Player` fails the suite and prompts adding the
    contract here.
    """

    missing_id = MISSING_ID

    @pytest.fixture
    def repo(self, player_repo):
        return player_repo

    @pytest.fixture
    def make_row(self, make_player):
        return make_player

    @pytest.fixture
    def new_fields(self):
        # A player row is its ID. Sequence-derived so repeated calls in one
        # test cannot collide.
        counter = iter(range(5_000_001, 5_000_100))

        def fields(**overrides) -> dict:
            return {"id": next(counter)} | overrides
        return fields

    @pytest.fixture
    def make_blocker(self):
        # Nothing holds a RESTRICT against a player — every child foreign
        # key cascades, so RESTRICTED_BY is None.
        return None

    @pytest.fixture
    async def related_row(
        self,
        player_repo: PlayerRepository,
        balance_repo: BalanceRepository,
        level_repo: LevelRepository,
        pity_repo: PityRepository,
        print_,
        make_copy,
    ):
        # Every declared relation has to be populated, and `cards` and
        # `balances` are lists the contract requires to be non-empty.
        # `register` writes the level and pity rows; the balance and the
        # copy have to be added.
        player = await player_repo.register(7_000_001)
        await balance_repo.add_balance(player.id, Currency.COIN, 100)
        await make_copy(print_, player_id=player.id)
        await level_repo.add_xp(player.id, 10)
        await pity_repo.increment_pity(player.id)
        return player


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_player_declares_the_expected_tiers(
    player_repo: PlayerRepository,
) -> None:
    assert player_repo.ENTITY == "player"
    assert player_repo.RESTRICTED_BY is None
    assert player_repo.ORDER_BY == ("created_at",)
    assert set(player_repo.RELATIONS) == {"cards", "level", "balances", "pity"}
    assert not hasattr(player_repo, "search")


def test_a_player_has_no_column_update_could_write() -> None:
    # The reason TestPlayerLifecycle omits UpdateContract. A player row is
    # an identity plus database-managed timestamps; if that stops being
    # true, the contract belongs back in the suite above.
    managed = {"created_at", "updated_at", "deleted_at"}
    columns = {column.name for column in Player.__table__.columns}

    assert columns - managed == {"id"}


# ── Register ──────────────────────────────────────────────────────────────────

async def test_register_creates_the_player(
    player_repo: PlayerRepository,
) -> None:
    player = await player_repo.register(4_001)

    assert player.id == 4_001
    assert await player_repo.get(4_001) is not None


async def test_register_leaves_the_player_active(
    player_repo: PlayerRepository,
) -> None:
    player = await player_repo.register(4_002)

    assert player.deleted_at is None


async def test_register_creates_the_level_record(
    player_repo: PlayerRepository,
    level_repo: LevelRepository,
) -> None:
    # Read on essentially every turn, so it is written up front rather
    # than lazily.
    await player_repo.register(4_003)

    level = await level_repo.get_level(4_003)
    assert level is not None
    assert level.total_xp == 0


async def test_register_creates_the_pity_record(
    player_repo: PlayerRepository,
    pity_repo: PityRepository,
) -> None:
    await player_repo.register(4_004)

    counter = await pity_repo.get_counter(4_004)
    assert counter is not None
    assert counter.count == 0


async def test_register_creates_no_balance_rows(
    player_repo: PlayerRepository,
    balance_repo: BalanceRepository,
) -> None:
    # Nine currencies, of which a new player has a real balance in one or
    # two — so rows arrive on the first write that needs one.
    await player_repo.register(4_005)

    assert await balance_repo.count_for(4_005) == 0


@pytest.mark.filterwarnings("ignore::sqlalchemy.exc.SAWarning")
async def test_register_rejects_a_duplicate_id(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    # The identity-map warning is noise from how the test provokes the
    # conflict; the IntegrityError is the behaviour under test.
    existing = await make_player()

    with pytest.raises(IntegrityError):
        await player_repo.register(existing.id)


# ── Exists ────────────────────────────────────────────────────────────────────

async def test_exists_is_true_for_an_active_player(
    player_repo: PlayerRepository,
    player,
) -> None:
    assert await player_repo.exists(player.id) is True


async def test_exists_is_false_for_an_unknown_id(
    player_repo: PlayerRepository,
) -> None:
    assert await player_repo.exists(MISSING_ID) is False


async def test_exists_is_false_for_a_soft_deleted_player(
    player_repo: PlayerRepository,
    player,
) -> None:
    # `exists` answers "is this an account in good standing" — a deleted
    # player is reachable through `get_deleted` and nowhere else.
    await player_repo.soft_delete(player.id)

    assert await player_repo.exists(player.id) is False


# ── Retention ─────────────────────────────────────────────────────────────────

def _deleted_at(days_ago: int) -> datetime:
    """A naive UTC timestamp `days_ago` in the past."""
    # `deleted_at` round-trips through SQLite as naive, so comparisons in
    # these tests have to be naive too.
    return datetime.now(UTC).replace(tzinfo=None) - timedelta(days=days_ago)


async def test_get_deleted_before_returns_expired_players(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    expired = await make_player(deleted_at=_deleted_at(30))

    found = await player_repo.get_deleted_before(_deleted_at(7))

    assert ids(found) == {expired.id}


async def test_get_deleted_before_excludes_players_inside_the_window(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    await make_player(deleted_at=_deleted_at(1))

    assert await player_repo.get_deleted_before(_deleted_at(7)) == []


async def test_get_deleted_before_excludes_active_players(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    await make_player()

    assert await player_repo.get_deleted_before(_deleted_at(7)) == []


async def test_get_deleted_before_is_ordered_oldest_registration_first(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    # A capped sweep has to take a deterministic slice, or an account can
    # be passed over indefinitely.
    first  = await make_player(deleted_at=_deleted_at(30))
    second = await make_player(deleted_at=_deleted_at(20))

    found = await player_repo.get_deleted_before(_deleted_at(7))

    assert [row.id for row in found] == [first.id, second.id]


async def test_get_deleted_before_respects_the_limit(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    for _ in range(3):
        await make_player(deleted_at=_deleted_at(30))

    assert len(await player_repo.get_deleted_before(_deleted_at(7), limit=2)) == 2


async def test_count_deleted_before_counts_expired_players(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    await make_player(deleted_at=_deleted_at(30))
    await make_player(deleted_at=_deleted_at(30))
    await make_player(deleted_at=_deleted_at(1))
    await make_player()

    assert await player_repo.count_deleted_before(_deleted_at(7)) == 2


async def test_count_deleted_before_is_uncapped_by_a_limited_read(
    player_repo: PlayerRepository,
    make_player,
) -> None:
    # The pair is what lets a capped sweep report how much is left.
    for _ in range(3):
        await make_player(deleted_at=_deleted_at(30))

    batch = await player_repo.get_deleted_before(_deleted_at(7), limit=1)

    assert len(batch) == 1
    assert await player_repo.count_deleted_before(_deleted_at(7)) == 3


# ── Purge ─────────────────────────────────────────────────────────────────────

async def test_delete_cascades_the_players_state(
    player_repo: PlayerRepository,
    balance_repo: BalanceRepository,
    level_repo: LevelRepository,
    pity_repo: PityRepository,
) -> None:
    # Every child foreign key carries ondelete=CASCADE, which is why
    # `_before_delete` has nothing to sweep here.
    await player_repo.register(4_010)
    await balance_repo.add_balance(4_010, Currency.COIN, 50)
    await level_repo.add_xp(4_010, 100)
    await pity_repo.increment_pity(4_010)

    await player_repo.delete(4_010)

    assert await balance_repo.count_for(4_010) == 0
    assert await level_repo.get_level(4_010) is None
    assert await pity_repo.get_counter(4_010) is None


async def test_delete_removes_a_soft_deleted_player(
    player_repo: PlayerRepository,
    player,
) -> None:
    # The retention sweep's path: soft-deleted first, then purged.
    await player_repo.soft_delete(player.id)

    await player_repo.delete(player.id)

    assert await player_repo.get_deleted(player.id) is None


async def test_a_purged_players_ban_survives(
    player_repo: PlayerRepository,
    ban_repo,
    player,
) -> None:
    # The whole reason banned_players has no foreign key to players:
    # purging an account must not launder a ban.
    await ban_repo.ban(player.id, reason="cheating", banned_by=1)

    await player_repo.delete(player.id)

    assert await player_repo.get(player.id) is None
    assert await ban_repo.is_banned(player.id) is True
