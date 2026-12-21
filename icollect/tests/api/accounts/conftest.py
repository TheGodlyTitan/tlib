from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from api.accounts import (
    AccountService,
    StatusCache,
)

from tests.database.factories import build_player
from tests.database.helpers import persist

if TYPE_CHECKING:
    from database.types import AsyncSession
    from database.models import Player


# `api.accounts` knows nothing about Discord, so neither does this
# suite: no bot, no interaction, no user double. The service runs against
# the real schema on in-memory SQLite, with `engine` and `session` from
# the root conftest, because the two things most worth pinning here are
# properties of the database rather than of the service: a balance row
# created lazily, and a ban surviving a purge. The cogs, checks and
# embeds that sit on top are tested in
# `tests/extensions/accounts/`, where the Discord doubles live.


PLAYER_ID = 500_001


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def cache() -> StatusCache:
    """
    An enabled `StatusCache` with a long TTL.

    Long enough that nothing expires mid-test by accident; the tests
    that care about expiry set their own TTL.
    """
    return StatusCache(ttl=300.0, max_entries=100, enabled=True)


@pytest.fixture
def service(session: AsyncSession) -> AccountService:
    """
    An `AccountService` with no cache, so every read hits the database.
    """
    return AccountService(session)


@pytest.fixture
def cached_service(session: AsyncSession, cache: StatusCache) -> AccountService:
    """
    An `AccountService` sharing the `cache` fixture, so a test can
    inspect what the service cached and invalidated.
    """
    return AccountService(session, cache=cache)


@pytest_asyncio.fixture
async def registered(service: AccountService) -> int:
    """
    A player registered through the service. Returns their ID.
    """
    await service.register(PLAYER_ID, {})
    return PLAYER_ID


@pytest_asyncio.fixture
async def other_player(session: AsyncSession) -> Player:
    """
    A second persisted player, for scoping assertions.
    """
    row = build_player()
    await persist(session, row)
    return row
