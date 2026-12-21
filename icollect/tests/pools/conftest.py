from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from api.content import CatalogBuilder
from lib.enums import (
    SeriesCategory,
    SeriesEra,
    ExpansionType,
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
    PrintFlags,
)

from pools import (
    PoolDefinition,
    PoolsConfig,
    RateWalker,
)

from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_pokedex,
    build_series,
    build_rarity,
    build_print,
    build_card,
    build_set,
)

if TYPE_CHECKING:
    from typing import Any, Callable
    from api.content import Catalog
    from database.types import AsyncSession
    from pools import WalkResult


# `engine` and `session` come from the root tests/conftest.py, so these
# pools build on a real `Catalog` assembled by `CatalogBuilder` from the
# real schema, the same arrangement the catalog suite uses. A pool's whole
# job is to read the catalog graph correctly, which a hand-rolled fake
# would not hold it to.


# ── The catalog ───────────────────────────────────────────────────────────────
#
# Weights and chances are chosen so every odds figure in the suite is an
# exact fraction that can be checked by hand, and so the unfiltered pool
# totals exactly 1.0:
#
#   series    s_main  3/4          s_side  1/4
#   expansion e_main  1/1          e_side  1/1
#   set       set_core 3/4  set_holo 1/4   set_promo 1/1
#
#   set_core   common 80%   core-1  w1 -> 1/4     print 100%  = 0.112500
#                           core-2  w3 -> 3/4     print  75%  = 0.253125
#                                                 core-2a 25% = 0.084375
#              rare   20%   core-3  w1 -> 1/1     print 100%  = 0.112500
#   set_holo   holo  100%   holo-4  w1 -> 1/1     print 100%  = 0.187500
#                                                 holo-4a  0% = 0.000000
#                           holo-5  w0 -> 0/1     print 100%  = 0.000000
#   set_promo  promo 100%   promo-1 w1 -> 1/1     print 100%  = 0.250000
#                                                       total = 1.000000
#
# Two of the eight prints are undrawable, and by different routes: holo-4a
# because the print's own chance is zero, holo-5 because its card carries
# no weight. Both paths to zero odds matter — `prune_zeros` has to drop
# them and a roll must never return either.

TOTAL_PRINTS    = 8
DRAWABLE_PRINTS = 6

ODDS = {
    "core-1":  0.112500,
    "core-2":  0.253125,
    "core-2a": 0.084375,
    "core-3":  0.112500,
    "holo-4":  0.187500,
    "holo-4a": 0.000000,
    "holo-5":  0.000000,
    "promo-1": 0.250000,
}

SET_ODDS = {
    "set_core":  0.5625,
    "set_holo":  0.1875,
    "set_promo": 0.2500,
}


@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    A small catalog with hand-checkable draw weights, persisted to the
    database.

    Two series, three sets, six cards and eight prints, spanning every
    dimension `PoolFilter` can filter on: rarity, supertype, subtypes,
    energy, artist, Pokedex number, secret status, variant and print flags.

    Returns
    -------
    `dict`
        The persisted ORM rows, keyed for assertions to reach into.
    """
    main = build_series(
        id="s_main", name="Main", weight=3.0,
        category=SeriesCategory.OFFICIAL, era=SeriesEra.VINTAGE,
    )
    side = build_series(
        id="s_side", name="Side", weight=1.0,
        category=SeriesCategory.OFFICIAL, era=SeriesEra.MODERN,
    )
    await persist(session, main, side)

    e_main = build_expansion(
        main.id, id="e_main", name="Main Expansion", code="ME",
        type=ExpansionType.REGULAR, weight=1.0,
    )
    e_side = build_expansion(
        side.id, id="e_side", name="Side Expansion", code="SE",
        type=ExpansionType.PROMO, weight=1.0,
    )
    await persist(session, e_main, e_side)

    core = build_set(e_main.id, id="set_core", name="Core", weight=3.0)
    holo = build_set(e_main.id, id="set_holo", name="Holos", weight=1.0, is_subset=True)
    promo = build_set(e_side.id, id="set_promo", name="Promos", weight=1.0)
    await persist(session, core, holo, promo)

    await persist(
        session,
        build_rarity(core.id, rarity=CardRarity.TCG_COMMON, chance=80.0),
        build_rarity(core.id, rarity=CardRarity.TCG_RARE, chance=20.0),
        build_rarity(holo.id, rarity=CardRarity.TCG_RARE_HOLO, chance=100.0),
        build_rarity(promo.id, rarity=CardRarity.TCG_BLACK_STAR_PROMO, chance=100.0),
    )

    pikachu = build_card(
        core.id, id="core-1", name="Pikachu", number="1", weight=1.0,
        rarity=CardRarity.TCG_COMMON, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.LIGHTNING,
        artist="Alpha",
    )
    bulbasaur = build_card(
        core.id, id="core-2", name="Bulbasaur", number="2", weight=3.0,
        rarity=CardRarity.TCG_COMMON, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.GRASS,
        artist="Beta",
    )
    potion = build_card(
        core.id, id="core-3", name="Potion", number="3", weight=1.0,
        rarity=CardRarity.TCG_RARE, supertype=CardSupertype.TRAINER,
        subtypes=CardSubtypes.ITEM, energy=CardEnergy.NONE,
        artist="Alpha", is_secret=True,
    )
    charizard = build_card(
        holo.id, id="holo-4", name="Charizard", number="4", weight=1.0,
        rarity=CardRarity.TCG_RARE_HOLO, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC | CardSubtypes.EX,
        energy=CardEnergy.FIRE | CardEnergy.COLORLESS,
        artist="Gamma",
    )
    # Weight 0 — reachable in the walk, never drawable.
    blank = build_card(
        holo.id, id="holo-5", name="Blank Energy", number="5", weight=0.0,
        rarity=CardRarity.TCG_RARE_HOLO, supertype=CardSupertype.ENERGY,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.NONE,
        artist="Gamma",
    )
    promo_pikachu = build_card(
        promo.id, id="promo-1", name="Pikachu", number="1", weight=1.0,
        rarity=CardRarity.TCG_BLACK_STAR_PROMO, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.LIGHTNING,
        artist="Beta",
    )
    cards = (pikachu, bulbasaur, potion, charizard, blank, promo_pikachu)
    await persist(session, *cards)

    await persist(
        session,
        build_pokedex(pikachu.id, 25),
        build_pokedex(bulbasaur.id, 1),
        build_pokedex(charizard.id, 6),
        build_pokedex(promo_pikachu.id, 25),
    )

    await persist(
        session,
        build_print(pikachu.id, chance=100.0),
        build_print(bulbasaur.id, chance=75.0),
        build_print(
            bulbasaur.id, id="core-2a", variant="Holofoil",
            chance=25.0, flags=PrintFlags.CHASE,
        ),
        build_print(potion.id, chance=100.0),
        build_print(charizard.id, chance=100.0),
        # Chance 0 — the other route to an undrawable print.
        build_print(
            charizard.id, id="holo-4a", variant="Reverse",
            chance=0.0, flags=PrintFlags.ERROR,
        ),
        build_print(blank.id, chance=100.0),
        build_print(promo_pikachu.id, chance=100.0, flags=PrintFlags.PROMO),
    )

    return {
        "main":      main,
        "side":      side,
        "e_main":    e_main,
        "e_side":    e_side,
        "core":      core,
        "holo":      holo,
        "promo":     promo,
        "pikachu":   pikachu,
        "bulbasaur": bulbasaur,
        "potion":    potion,
        "charizard": charizard,
        "blank":     blank,
        "promo_pikachu": promo_pikachu,
    }


@pytest_asyncio.fixture
async def store(catalog, session: AsyncSession) -> Catalog:
    """
    A `Catalog` built over the `catalog` fixture, strictly validated.
    """
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = True,
        strict          = True,
    )
    return await builder.build()


# ── Pools ─────────────────────────────────────────────────────────────────────

@pytest.fixture
def config() -> Callable[..., PoolsConfig]:
    """
    A `PoolsConfig` factory — quiet by default, overridable per test.
    """
    def make(**overrides: Any) -> PoolsConfig:
        return PoolsConfig(**{
            "warn_odds_deviation": None,
            **overrides,
        })
    return make


@pytest.fixture
def defn() -> Callable[..., PoolDefinition]:
    """
    A `PoolDefinition` factory. Every pool needs an id and almost no test
    cares which, so it defaults.
    """
    def make(pool_id: str = "test_pool", **overrides: Any) -> PoolDefinition:
        return PoolDefinition(id=pool_id, **overrides)
    return make


@pytest.fixture
def walker(store: Catalog) -> RateWalker:
    """
    A `RateWalker` over the built catalog.
    """
    return RateWalker(store)


@pytest.fixture
def walk(walker: RateWalker, defn) -> Callable[..., WalkResult]:
    """
    Walk the catalog for a definition described inline.

    The definition is what almost every walker test varies, so building it
    and walking it is one call:

        result = walk(include={"rarities": ["tcg_rare"]})
    """
    def run(**overrides: Any) -> WalkResult:
        return walker.walk(defn(**overrides))
    return run


# ── Assertions ────────────────────────────────────────────────────────────────

@pytest.fixture
def print_ids() -> Callable[[Any], set[str]]:
    """
    Collect print ids out of anything carrying them — rates, prints, or a
    pool's odds mapping. Filter assertions then read as one set comparison,
    so a failure names exactly which prints leaked in or went missing.
    """
    def collect(source: Any) -> set[str]:
        if hasattr(source, "prints"):
            source = source.prints
        if hasattr(source, "print_odds"):
            source = source.print_odds
        return {
            str(getattr(item, "print_id", None) or getattr(item, "id", item))
            for item in source
        }
    return collect
