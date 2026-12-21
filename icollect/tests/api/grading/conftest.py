from __future__ import annotations
from typing import TYPE_CHECKING
from random import Random

import pytest
import pytest_asyncio

from api.content import CatalogBuilder
from api.accounts import AccountService
from api.grading import (
    GradingAPIConfig,
    GradingService,
)
from database.repositories import (
    GradingRepository,
    BalanceRepository,
    SettingRepository,
    CopyRepository,
)
from lib.enums import (
    CardRarity,
    CopyGrade,
    CopySource,
    Currency,
)

from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_series,
    build_rarity,
    build_print,
    build_card,
    build_copy,
    build_set,
)

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
        Any,
    )
    from api.content import Catalog
    from database.models import CardCopy
    from database.types import AsyncSession


# This suite runs the service against the real schema on in-memory
# SQLite and a real `Catalog` built through `CatalogBuilder`. Both
# halves of the feature's interesting behaviour are properties of those
# rather than of the service: the cost and the duration come off a
# card's rarity in the cached graph, and the copy lock, the debit and
# the idempotent claim are all things the database either enforces or
# does not.
#
# Only the randomness is controlled, through the seeded `Random` the
# roller takes — which is the injection it exists for.


# The rarity the two tables below price explicitly, and one they do
# not. `build_card` defaults to TCG_COMMON, so a card at the unlisted
# rarity has to say so at the call site.
LISTED   = CardRarity.TCG_COMMON
UNLISTED = CardRarity.TCG_RARE_HOLO

COMMON_COST     = 250
COMMON_DURATION = 900
DEFAULT_COST     = 500
DEFAULT_DURATION = 3600


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> GradingAPIConfig:
    """
    Build a `GradingAPIConfig`, overriding the fields a test names.

    Two slots rather than the shipped three, so a board can be filled
    without a test having to write a third submission to prove the
    refusal.

    The curve is one tier at weight 1, which makes the roll
    deterministic without the seeded `Random` having to be reasoned
    about. A test that cares which tier was rolled passes its own
    `grades`.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `GradingAPIConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "slots": 2,
        "costs": {
            "currency":  Currency.COIN,
            "default":   DEFAULT_COST,
            "by_rarity": {LISTED: COMMON_COST},
        },
        "durations": {
            "default":   DEFAULT_DURATION,
            "by_rarity": {LISTED: COMMON_DURATION},
        },
        "grades": {CopyGrade.FINE: 1},
    }
    return GradingAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def config() -> GradingAPIConfig:
    """Two slots, a priced common, and a curve that always rolls FINE."""
    return build_config()


# ── Catalog ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    Two cards under one set, one at a priced rarity and one not.

    That is the whole branch the two rarity tables carry: a listed
    rarity takes its own figure and everything else takes the default.

    Returns
    -------
    `dict`
        The persisted print rows, keyed for the tests to reach into.
    """
    series = build_series()
    await persist(session, series)

    expansion = build_expansion(series.id)
    await persist(session, expansion)

    set_ = build_set(expansion.id)
    await persist(session, set_)

    # The strict integrity check refuses a set holding cards at a
    # rarity it does not configure, so the set declares both.
    await persist(
        session,
        build_rarity(set_.id, rarity=LISTED),
        build_rarity(set_.id, rarity=UNLISTED, chance=5.0),
    )

    common = build_card(set_.id, name="Pidgey", rarity=LISTED)
    holo   = build_card(set_.id, name="Charizard", rarity=UNLISTED)
    await persist(session, common, holo)

    common_print = build_print(common.id)
    holo_print   = build_print(holo.id)
    await persist(session, common_print, holo_print)

    return {"common": common_print, "holo": holo_print}


@pytest_asyncio.fixture
async def store(catalog: dict, session: AsyncSession) -> Catalog:
    """A real `Catalog` built over the `catalog` fixture."""
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = True,
        strict          = True,
    )
    return await builder.build()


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
    """A `BalanceRepository`, for funding a player and reading them back."""
    return BalanceRepository(session)


@pytest.fixture
def copies(session: AsyncSession) -> CopyRepository:
    """A `CopyRepository`, for seeding copies and reading their state."""
    return CopyRepository(session)


@pytest.fixture
def submissions(session: AsyncSession) -> GradingRepository:
    """A `GradingRepository`, for reading back what the service wrote."""
    return GradingRepository(session)


@pytest.fixture
def settings(session: AsyncSession) -> SettingRepository:
    """A `SettingRepository`, for turning a player's notifications off."""
    return SettingRepository(session)


@pytest_asyncio.fixture
async def player(accounts: AccountService) -> int:
    """
    A registered player, funded well past any one submission.

    Returns
    -------
    `int`
        Their Discord ID.
    """
    player_id = 900_001
    await accounts.register(player_id, {})
    return player_id


@pytest_asyncio.fixture
async def funded(
    player:   int,
    balances: BalanceRepository,
) -> int:
    """
    `player`, holding ten thousand coins.

    Registration grants whatever its own config says, which this suite
    does not configure, so a test that needs to afford a submission
    funds the player explicitly.

    Returns
    -------
    `int`
        Their Discord ID.
    """
    await balances.add_balance(player, Currency.COIN, 10_000)
    return player


# ── Copies ────────────────────────────────────────────────────────────────────

@pytest.fixture
def make_owned(
    session: AsyncSession,
    catalog: dict,
) -> Callable[..., Awaitable[CardCopy]]:
    """
    Build and persist a copy the given player owns.

    Defaults to the priced common print, so a test that does not care
    about rarity gets the cheaper, faster one. Pass `print_="holo"` for
    the unlisted rarity, or any column of `CardCopy` to override it.
    """
    async def make(
        player_id: int,
        print_:    str = "common",
        **overrides,
    ) -> CardCopy:
        card_print = catalog[print_]
        row = build_copy(
            card_print.id,
            card_print.card_id,
            player_id,
            **({"source": CopySource.DRAWN} | overrides),
        )
        await persist(session, row)
        return row
    return make


# ── The Service ───────────────────────────────────────────────────────────────

@pytest.fixture
def rng() -> Random:
    """A seeded `Random`, so a roll is reproducible across runs."""
    return Random(1)


@pytest.fixture
def service(
    session: AsyncSession,
    store:   Catalog,
    config:  GradingAPIConfig,
    rng:     Random,
) -> GradingService:
    """A `GradingService` over the test session, catalog and seeded roll."""
    return GradingService(
        session,
        catalog   = store,
        slots     = config.slots,
        costs     = config.costs,
        durations = config.durations,
        grades    = config.grades,
        rng       = rng,
    )
