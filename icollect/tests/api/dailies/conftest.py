from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    date,
    time,
    UTC,
)
from random import Random

import pytest
import pytest_asyncio

from api.content import CatalogBuilder
from pools import PrintPool
from api.accounts import AccountService
from api.dailies import (
    DailiesAPIConfig,
    DailyService,
)
from api.dailies import service as service_module
from database.repositories import (
    SettingRepository,
    BalanceRepository,
    PlayerRepository,
    DailyRepository,
    CopyRepository,
)
from lib.enums import Currency

from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_series,
    build_rarity,
    build_print,
    build_card,
    build_set,
)

if TYPE_CHECKING:
    from typing import (
        Callable,
        Any,
    )
    from api.content import Catalog
    from database.models import PrintRow
    from database.types import AsyncSession


# This suite runs the service against the real schema on in-memory
# SQLite and a real `Catalog` built through `CatalogBuilder`. Three of
# the four things worth pinning are properties of those rather than of
# the service: one claim per day is the primary key's doing, the credit
# and the ledger entry are the economy's, and an issued copy's sequence
# number and tag are `CopyRepository`'s.
#
# The fourth is the clock, and the whole feature hangs off it, so the
# suite controls it. See `clock`.


POOL_ID = "dailypool"

BASE_XP   = 30
BASE_COIN = 100

TIER_AT   = 3
TIER_COIN = 50

FIRST_MILESTONE_AT   = 2
FIRST_MILESTONE_COIN = 500
LAST_MILESTONE_AT    = 4
LAST_MILESTONE_COIN  = 900


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> DailiesAPIConfig:
    """
    Build a `DailiesAPIConfig`, overriding the sections a test names.

    Every figure is fixed rather than a spread, so a test asserts the
    exact amount a claim paid instead of a range it fell inside. The
    spreads and the `Random` that rolls them are `test_rewards.py`'s
    subject, where no session is involved.

    The thresholds are small for the same reason: a milestone at two
    claims is reached by a test writing two days, where the shipped
    file's first one would need five.

    Parameters
    ----------
    **overrides
        Section values merged over the defaults.

    Returns
    -------
    `DailiesAPIConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "reward": {
            "xp":       BASE_XP,
            "currency": {Currency.COIN: BASE_COIN},
        },
        "streaks": {
            TIER_AT: {"currency": {Currency.COIN: TIER_COIN}},
        },
        "milestones": {
            FIRST_MILESTONE_AT: {
                "currency": {Currency.COIN: FIRST_MILESTONE_COIN},
            },
            LAST_MILESTONE_AT: {
                "currency": {Currency.COIN: LAST_MILESTONE_COIN},
            },
        },
    }
    return DailiesAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def config() -> DailiesAPIConfig:
    """A fixed base reward, one streak tier, and two milestones."""
    return build_config()


# ── The Clock ─────────────────────────────────────────────────────────────────

TODAY = date(2026, 3, 15)
"""The day `clock` starts on, mid-month in a 31-day month."""


class FrozenClock:
    """
    Stands in for `datetime`, answering `now` with one fixed instant.

    The service reads `datetime.now(zone).date()` and measures the
    claim, the streak and the month from it, so a suite covering a run
    across days, a month's claim count and a month rolling over has to
    be able to say which day it is. Patching the module attribute is
    the seam: the service takes no clock, and giving it one would be
    API only a test wants.

    An instant, not a wall clock
    ----------------------------
    `now` converts rather than combines, so the zone it is handed
    decides which day comes back. Combining would have pinned noon on
    the frozen day in every zone, which is the one thing a suite about
    `ACCOUNT_TIMEZONE` must not do: every zone case would have passed
    against a service that ignored the setting entirely.

    Noon UTC, so a test cannot pass by accident on a service that
    dropped the `.date()` and compared timestamps — and so the frozen
    day is still the UTC day, which is what every case that does not
    name a zone is written against.
    """

    def __init__(self, day: date) -> None:
        self.day = day

    def now(self, tz: Any = UTC) -> datetime:
        """Return noon UTC on the frozen day, as `tz` reads it."""
        instant = datetime.combine(self.day, time(12), tzinfo=UTC)

        return instant.astimezone(tz)


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Callable[[date], None]:
    """
    Move the UTC day the service reads.

    Starts on `TODAY`, mid-month in a 31-day month, so a test can write
    claims on either side of it without leaving the month.

    Autouse without the leading underscore the convention asks of one,
    because tests do name it: every case here depends on which day it
    is, and the ones that only need a day to be fixed would otherwise
    run against the real calendar and fail on the first of a month.
    Those that move the day take it as a parameter.
    """
    def set_day(day: date) -> None:
        monkeypatch.setattr(service_module, "datetime", FrozenClock(day))

    set_day(TODAY)
    return set_day


# ── Catalog ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def card_print(session: AsyncSession) -> PrintRow:
    """
    One print under one set, which is every card a daily can pay.

    A pool narrowed to a single print is what makes a granted card
    assertable: the test says which print came back rather than which
    of several it might have.
    """
    series = build_series()
    await persist(session, series)

    expansion = build_expansion(series.id)
    await persist(session, expansion)

    set_ = build_set(expansion.id)
    await persist(session, set_)

    # The strict integrity check refuses a set holding cards at a
    # rarity it does not configure.
    card = build_card(set_.id, name="Pidgey")
    await persist(session, build_rarity(set_.id, rarity=card.rarity))
    await persist(session, card)

    row = build_print(card.id)
    await persist(session, row)
    return row


@pytest_asyncio.fixture
async def store(card_print: PrintRow, session: AsyncSession) -> Catalog:
    """A real `Catalog` built over the `card_print` fixture."""
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = True,
        strict          = True,
    )
    return await builder.build()


# ── Pools ─────────────────────────────────────────────────────────────────────

class FakePoolManager:
    """
    Stands in for `PoolManager`, holding pools a test states outright.

    The service asks a manager one thing, for a pool by its id, so
    that is the whole surface. Building a real pool means running a
    walk, which would make a claim test depend on odds arithmetic
    `tests/pools` already pins. This is the stand-in the draw
    suite keeps, for the same reason.
    """

    def __init__(self, pools: dict[str, PrintPool]) -> None:
        self._pools = pools

    def get_pool(self, pool_id: str, /) -> PrintPool:
        return self._pools[pool_id]


@pytest.fixture
def pools(card_print: PrintRow) -> FakePoolManager:
    """One pool holding the one print, at certainty."""
    return FakePoolManager({
        POOL_ID: PrintPool(id=POOL_ID, print_odds={card_print.id: 1.0}),
    })


# ── The Player ────────────────────────────────────────────────────────────────

@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """
    An uncached `AccountService`, for registering and banning a player.

    Uncached on purpose: the suite asserts on what the database holds,
    rather than on what an earlier assertion cached.
    """
    return AccountService(session)


@pytest.fixture
def balances(session: AsyncSession) -> BalanceRepository:
    """A `BalanceRepository`, for reading back what a claim credited."""
    return BalanceRepository(session)


@pytest.fixture
def copies(session: AsyncSession) -> CopyRepository:
    """A `CopyRepository`, for reading back the copies a claim minted."""
    return CopyRepository(session)


@pytest.fixture
def players(session: AsyncSession) -> PlayerRepository:
    """A `PlayerRepository`, for the registration day a board reads."""
    return PlayerRepository(session)


@pytest.fixture
def dailies(session: AsyncSession) -> DailyRepository:
    """A `DailyRepository`, for seeding past claims and reading rows back."""
    return DailyRepository(session)


@pytest.fixture
def settings(session: AsyncSession) -> SettingRepository:
    """
    A `SettingRepository`, for moving a player into another zone.

    The repository and not `SettingsService`: that one refuses a
    setting the config does not list, and this suite builds no settings
    config at all.
    """
    return SettingRepository(session)


@pytest_asyncio.fixture
async def player(accounts: AccountService) -> int:
    """
    A registered player.

    Returns
    -------
    `int`
        Their Discord ID.
    """
    player_id = 900_001
    await accounts.register(player_id, {})
    return player_id


# ── The Service ───────────────────────────────────────────────────────────────

@pytest.fixture
def rng() -> Random:
    """A seeded `Random`, so a roll is reproducible across runs."""
    return Random(1)


@pytest.fixture
def make_service(
    session: AsyncSession,
    store:   Catalog,
    pools:   FakePoolManager,
    rng:     Random,
) -> Callable[..., DailyService]:
    """
    Build a `DailyService` over the test session, catalog and pool.

    Takes the config, because half this suite's cases are a different
    set of figures rather than a different sequence of calls.

    No unlock curve: nothing here asserts on a level crossing, and an
    empty curve is what `grant_xp` writes nothing extra for.
    """
    def make(config: DailiesAPIConfig) -> DailyService:
        return DailyService(
            session,
            catalog = store,
            pools   = pools,
            config  = config,
            unlocks = {},
            rng     = rng,
        )
    return make


@pytest.fixture
def service(
    make_service: Callable[..., DailyService],
    config:       DailiesAPIConfig,
) -> DailyService:
    """A `DailyService` over the suite's default figures."""
    return make_service(config)

