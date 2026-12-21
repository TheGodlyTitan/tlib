from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from api.accounts import AccountService
from api.leveling import LevelingService
from lib.enums import Unlock

if TYPE_CHECKING:
    from typing import Mapping
    from database.types import AsyncSession


# `api.leveling` has no Discord import at all, so neither does this
# suite: no bot, no interaction, no user. The service runs against the
# real schema on in-memory SQLite, through `engine` and `session` in the
# root conftest, because what it does is grant rows and read them back,
# and the invariant most worth having, an unlock surviving a level
# raised above the player who holds it, is a property of the rows that a
# faked repository would assert nothing about.
#
# The curve arrives as a plain mapping rather than a
# `LevelingAPIConfig`. That is the service's real signature, and it is
# why the package needs no config module: the curve is authored in
# `config/api/leveling.yml` and nothing here reads it.
#
# `_curve` keys the mapping by `Unlock` before the service sees it. The
# curves below are written with `.value` strings, which is what the
# tests compose overrides against, and `LevelingAPIConfig` coerces on
# the way through. Doing it here keeps that coercion without this suite
# importing that config to get it.


PLAYER_ID = 700_001


# ── Curves ────────────────────────────────────────────────────────────────────

def _curve(mapping: Mapping[str | Unlock, int | None]) -> dict[Unlock, int | None]:
    """
    Key a curve by `Unlock`, whatever it was written with.

    Parameters
    ----------
    mapping : `Mapping[str | Unlock, int | None]`
        A curve keyed by enum member or by its value.

    Returns
    -------
    `dict[Unlock, int | None]`
        The same curve, keyed by member.
    """
    return {Unlock(key): level for key, level in mapping.items()}


def default_curve() -> dict[str, int]:
    """
    Every unlock one level apart, in the enum's own order.

    Derived from the enum rather than restating the shipped table, so a
    member added to `Unlock` cannot leave this mapping incomplete.
    """
    return {
        unlock.value: level
        for level, unlock in enumerate(Unlock, start=1)
    }


def full_curve(level: int) -> dict[str, int]:
    """
    Every unlock at one level, for a test that wants them all granted
    or all withheld at once.

    Parameters
    ----------
    level : `int`
        The level to put every unlock at.

    Returns
    -------
    `dict[str, int]`
        A complete mapping, keyed as the tests compose overrides.
    """
    return {unlock.value: level for unlock in Unlock}


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def service(session: AsyncSession) -> LevelingService:
    """A `LevelingService` on the default curve."""
    return LevelingService(session, unlocks=_curve(default_curve()))


@pytest.fixture
def make_service(session: AsyncSession):
    """
    Build a `LevelingService` on a curve of the test's choosing.

    Retuning the curve between two services over one session is how the
    permanence tests work: grant on one curve, read on another, and
    assert the rows did not move.
    """
    def make(**overrides) -> LevelingService:
        curve = overrides.get("unlocks", default_curve())
        return LevelingService(session, unlocks=_curve(curve))
    return make


@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """
    An uncached `AccountService`, for registering a player.

    Uncached on purpose: the suite asserts on what the database holds,
    not on what a previous assertion cached.
    """
    return AccountService(session)


@pytest_asyncio.fixture
async def registered(accounts: AccountService) -> int:
    """A player registered through the account service. Returns their ID."""
    await accounts.register(PLAYER_ID, {})
    return PLAYER_ID
