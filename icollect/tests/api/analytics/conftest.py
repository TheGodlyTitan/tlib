from __future__ import annotations
from typing import TYPE_CHECKING
import uuid

import pytest
import pytest_asyncio

from api.content import CatalogBuilder
from api.analytics import GameAnalyticsService
from database.repositories import DrawHistoryRepository
from lib.enums import (
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
    SeriesEra,
)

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
    from typing import Awaitable, Callable
    from api.content import Catalog
    from database.types import AsyncSession


# Every figure this service reports is a read, so the suite runs
# against the real schema on in-memory SQLite with `engine` and
# `session` from the root conftest, and against a real `Catalog`
# built by `CatalogBuilder`. Both halves matter: the row counts walk
# `Base.metadata`, the page figures are SQLite pragmas, and the draw
# panel resolves ids against the cached graph rather than joining in
# SQL — a hand-rolled catalog would pin the fold and not the graph it
# folds over.
#
# `tests/bot/cogs/admin/test_analytics.py` already covers the three
# private folds against a hand-written catalog, and the windowed
# repository queries underneath them. What is new here is the five
# public methods, which nothing has ever called.


POOL_IDS = ("standard", "premium")


# ── Pools ─────────────────────────────────────────────────────────────────────

class FakePools:
    """
    Stands in for `PoolManager`, which only lends its pool ids here.

    `pool_ids` is the only member the service reads off the manager,
    and it reads it to ask the draw log one count per id. A real
    `PoolManager` needs a validated rate config over a real catalog,
    which is `tests/pools`' subject rather than this one's.
    """

    def __init__(self, *pool_ids: str) -> None:
        self.pool_ids = pool_ids or POOL_IDS


# ── Catalog ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    Three series holding four, one and no prints.

    The spread is what the content panel reports on: a series with no
    prints has to appear at zero rather than be dropped, and two series
    with different totals are what an ordering can get backwards.

    Returns
    -------
    `dict`
        The persisted rows, keyed for the tests to reach into.
    """
    original  = build_series(name="Original", era=SeriesEra.VINTAGE)
    paldea    = build_series(name="Scarlet", era=SeriesEra.MODERN)
    announced = build_series(name="Announced", era=SeriesEra.MODERN)
    await persist(session, original, paldea, announced)

    base  = build_expansion(original.id, name="Base")
    promo = build_expansion(paldea.id, name="Paldea")
    await persist(session, base, promo)

    base_set  = build_set(base.id, name="Base Set")
    promo_set = build_set(promo.id, name="Promos")
    await persist(session, base_set, promo_set)

    await persist(
        session,
        build_rarity(base_set.id, rarity=CardRarity.TCG_COMMON, chance=80.0),
        build_rarity(
            base_set.id, rarity=CardRarity.TCG_RARE_HOLO, chance=20.0,
        ),
        build_rarity(
            promo_set.id, rarity=CardRarity.TCG_COMMON, chance=100.0,
        ),
    )

    pikachu = build_card(
        base_set.id, name="Pikachu", rarity=CardRarity.TCG_COMMON,
        energy=CardEnergy.LIGHTNING, subtypes=CardSubtypes.BASIC,
    )
    charizard = build_card(
        base_set.id, name="Charizard", rarity=CardRarity.TCG_RARE_HOLO,
        energy=CardEnergy.FIRE, subtypes=CardSubtypes.BASIC,
    )
    potion = build_card(
        promo_set.id, name="Potion", rarity=CardRarity.TCG_COMMON,
        energy=CardEnergy.NONE, subtypes=CardSubtypes.ITEM,
        supertype=CardSupertype.TRAINER,
    )
    await persist(session, pikachu, charizard, potion)

    pikachu_print   = build_print(pikachu.id)
    charizard_print = build_print(charizard.id)
    charizard_holo  = build_print(charizard.id, variant="Reverse Holo")
    potion_print    = build_print(potion.id)
    await persist(
        session,
        pikachu_print,
        charizard_print,
        charizard_holo,
        potion_print,
    )

    return {
        "original":        original,
        "paldea":          paldea,
        "announced":       announced,
        "base":            base,
        "promo":           promo,
        "base_set":        base_set,
        "promo_set":       promo_set,
        "pikachu":         pikachu,
        "charizard":       charizard,
        "potion":          potion,
        "pikachu_print":   pikachu_print,
        "charizard_print": charizard_print,
        "charizard_holo":  charizard_holo,
        "potion_print":    potion_print,
    }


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


# ── The Service ───────────────────────────────────────────────────────────────

@pytest.fixture
def make_service(
    session: AsyncSession,
    store:   Catalog,
) -> Callable[..., GameAnalyticsService]:
    """
    A `GameAnalyticsService` factory over the built catalog.

    The window defaults small enough that a test can push entries out
    of it by writing a handful of rows rather than a thousand.
    """
    def make(
        *,
        window:   int = 5,
        pool_ids: tuple[str, ...] = POOL_IDS,
    ) -> GameAnalyticsService:
        return GameAnalyticsService(
            session,
            catalog = store,
            pools   = FakePools(*pool_ids),
            window  = window,
        )
    return make


@pytest.fixture
def service(
    make_service: Callable[..., GameAnalyticsService],
) -> GameAnalyticsService:
    """A service over a five-entry window and the two configured pools."""
    return make_service()


# ── The Draw Log ──────────────────────────────────────────────────────────────

@pytest.fixture
def history(session: AsyncSession) -> DrawHistoryRepository:
    """A `DrawHistoryRepository`, for seeding the log the panel reads."""
    return DrawHistoryRepository(session)


@pytest.fixture
def draw(history: DrawHistoryRepository) -> Callable[..., Awaitable[None]]:
    """
    Append one draw to the log.

    Defaults everything a test does not name, so a test that cares only
    about the pool says only the pool.
    """
    async def record(
        print_id:  str,
        card_id:   str,
        *,
        player_id: int = 700_001,
        pool_id:   str = "standard",
        was_pity:  bool | None = None,
    ) -> None:
        await history.record(
            player_id = player_id,
            print_id  = print_id,
            card_id   = card_id,
            copy_id   = uuid.uuid4(),
            pool_id   = pool_id,
            odds      = 1.0,
            was_pity  = was_pity,
        )
    return record
