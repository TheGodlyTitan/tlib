from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.repositories.content import (
    ExpansionRepository,
    CopyRepository,
    SeriesRepository,
    PrintRepository,
    CardRepository,
    SetRepository,
)
from database.repositories.players import (
    AchievementRepository,
    GradingRepository,
    WishlistRepository,
    BalanceRepository,
    SettingRepository,
    PlayerRepository,
    UnlockRepository,
    LevelRepository,
    PityRepository,
    StatRepository,
    BanRepository,
)
from database.repositories.history import PaymentHistoryRepository

if TYPE_CHECKING:
    from database.types import AsyncSession


# ── Repositories ──────────────────────────────────────────────────────────────
#
# One fixture per content repository, all sharing the test's single
# session. A test that needs to reach across layers — counting a set's
# cards, say — asks for both repositories rather than dropping to raw
# SQL.
#
# These bind the content repositories, which inherit their lifecycle from
# the base tiers in database.repositories.repository.

@pytest.fixture
def series_repo(session: AsyncSession) -> SeriesRepository:
    """
    A SeriesRepository bound to the test session.
    """
    return SeriesRepository(session)


@pytest.fixture
def expansion_repo(session: AsyncSession) -> ExpansionRepository:
    """
    An ExpansionRepository bound to the test session.
    """
    return ExpansionRepository(session)


@pytest.fixture
def set_repo(session: AsyncSession) -> SetRepository:
    """
    A SetRepository bound to the test session.
    """
    return SetRepository(session)


@pytest.fixture
def card_repo(session: AsyncSession) -> CardRepository:
    """
    A CardRepository bound to the test session.
    """
    return CardRepository(session)


@pytest.fixture
def print_repo(session: AsyncSession) -> PrintRepository:
    """
    A PrintRepository bound to the test session.
    """
    return PrintRepository(session)


@pytest.fixture
def copy_repo(session: AsyncSession) -> CopyRepository:
    """
    A CopyRepository bound to the test session.
    """
    return CopyRepository(session)


# ── Player Repositories ───────────────────────────────────────────────────────
#
# `PlayerRepository` and `GradingRepository` are the two of these on the
# CrudRepository / SoftDeleteRepository tiers. Only the first runs against
# the contract suites in `contracts.py`: a submission has no soft delete
# and no relation to populate, and `test_grading_repository.py` holds it to
# its own two reads and its one transition instead. The rest compose
# `PlayerStateRepository` — keyed on `player_id`, with no `id` of their
# own — and are held to their own behaviour in their own files.

@pytest.fixture
def player_repo(session: AsyncSession) -> PlayerRepository:
    """
    A PlayerRepository bound to the test session.
    """
    return PlayerRepository(session)


@pytest.fixture
def balance_repo(session: AsyncSession) -> BalanceRepository:
    """
    A BalanceRepository bound to the test session.
    """
    return BalanceRepository(session)


@pytest.fixture
def level_repo(session: AsyncSession) -> LevelRepository:
    """
    A LevelRepository bound to the test session.
    """
    return LevelRepository(session)


@pytest.fixture
def unlock_repo(session: AsyncSession) -> UnlockRepository:
    """
    An UnlockRepository bound to the test session.
    """
    return UnlockRepository(session)


@pytest.fixture
def achievement_repo(session: AsyncSession) -> AchievementRepository:
    """
    An AchievementRepository bound to the test session.
    """
    return AchievementRepository(session)


@pytest.fixture
def stat_repo(session: AsyncSession) -> StatRepository:
    """
    A StatRepository bound to the test session.
    """
    return StatRepository(session)


@pytest.fixture
def setting_repo(session: AsyncSession) -> SettingRepository:
    """
    A SettingRepository bound to the test session.
    """
    return SettingRepository(session)


@pytest.fixture
def pity_repo(session: AsyncSession) -> PityRepository:
    """
    A PityRepository bound to the test session.
    """
    return PityRepository(session)


@pytest.fixture
def wishlist_repo(session: AsyncSession) -> WishlistRepository:
    """
    A WishlistRepository bound to the test session.
    """
    return WishlistRepository(session)


@pytest.fixture
def grading_repo(session: AsyncSession) -> GradingRepository:
    """
    A GradingRepository bound to the test session.
    """
    return GradingRepository(session)


@pytest.fixture
def ban_repo(session: AsyncSession) -> BanRepository:
    """
    A BanRepository bound to the test session.
    """
    return BanRepository(session)


# ── History Repositories ──────────────────────────────────────────────────────
#
# On `AppendOnlyRepository`, which is neither of the two tiers above: no
# `id`-keyed update, no soft delete, no `player_id` scope. A log row is
# written once and read back, so these fixtures exist to be appended to
# and queried and nothing else.

@pytest.fixture
def payment_repo(session: AsyncSession) -> PaymentHistoryRepository:
    """
    A PaymentHistoryRepository bound to the test session.
    """
    return PaymentHistoryRepository(session)
