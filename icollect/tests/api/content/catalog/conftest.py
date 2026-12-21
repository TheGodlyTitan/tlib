from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from api.content import CatalogBuilder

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
    from typing import Any
    from api.content import Catalog
    from database.types import AsyncSession


type BuildSettings = dict[str, Any]
"""`CatalogBuilder`'s keyword settings, as a splattable mapping."""


# `engine` and `session` come from the root tests/conftest.py, so the
# catalog suite builds against the same real schema the repositories are
# tested on rather than a hand-rolled fake.


# ── Configuration ─────────────────────────────────────────────────────────────

@pytest.fixture
def settings() -> BuildSettings:
    """
    Strict build settings.

    Size measurement is off: it walks every reference in the graph and
    the figure is not what these tests are about.
    """
    return {
        "measure_size":    False,
        "check_integrity": True,
        "strict":          True,
    }


@pytest.fixture
def lenient_settings() -> BuildSettings:
    """
    As `settings`, but integrity problems are logged rather than raised.
    """
    return {
        "measure_size":    False,
        "check_integrity": True,
        "strict":          False,
    }


# ── Building ──────────────────────────────────────────────────────────────────

@pytest.fixture
def build(session: AsyncSession, settings: BuildSettings):
    """
    Build a store from whatever is currently in the test database.
    """
    async def run(overrides: BuildSettings | None = None) -> Catalog:
        return await CatalogBuilder(session, **(overrides or settings)).build()
    return run


# ── Catalog ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def catalog(session: AsyncSession) -> dict:
    """
    A small but structurally complete catalog persisted to the database.

    One series, two expansions (one regular with a primary set plus a
    subset, one promo), and cards spanning several rarities, supertypes,
    energies and Pokedex numbers — enough that every index has more than
    one bucket and every graph edge is exercised.

    Returns
    -------
    `dict`
        The persisted ORM rows, keyed for assertions to reach into.
    """
    from datetime import date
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

    series = build_series(
        id="tcg_base", name="Original",
        category=SeriesCategory.OFFICIAL, era=SeriesEra.VINTAGE,
        release_date=date(1999, 1, 9),
    )
    await persist(session, series)

    base = build_expansion(
        series.id, id="base1", name="Base Set", code="BS",
        type=ExpansionType.REGULAR, release_date=date(1999, 1, 9),
    )
    promo = build_expansion(
        series.id, id="basep", name="Wizards Black Star Promos", code="PR",
        type=ExpansionType.PROMO, release_date=date(1999, 7, 1),
    )
    await persist(session, base, promo)

    base_set = build_set(base.id, id="base_set", name="Base Set", is_subset=False)
    holo_set = build_set(base.id, id="base_holo", name="Base Holos", is_subset=True)
    promo_set = build_set(promo.id, id="promo_set", name="Promos", is_subset=False)
    await persist(session, base_set, holo_set, promo_set)

    await persist(
        session,
        build_rarity(base_set.id, rarity=CardRarity.TCG_COMMON, chance=70.0),
        build_rarity(base_set.id, rarity=CardRarity.TCG_RARE, chance=30.0),
        build_rarity(holo_set.id, rarity=CardRarity.TCG_RARE_HOLO, chance=100.0),
        build_rarity(promo_set.id, rarity=CardRarity.TCG_BLACK_STAR_PROMO, chance=100.0),
    )

    # Collector numbers deliberately out of lexical order, so the
    # builder's numeric sort is actually under test.
    pikachu = build_card(
        base_set.id, id="base_set-10", name="Pikachu", number="10",
        rarity=CardRarity.TCG_COMMON, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.LIGHTNING,
        artist="Mitsuhiro Arita",
    )
    bulbasaur = build_card(
        base_set.id, id="base_set-2", name="Bulbasaur", number="2",
        rarity=CardRarity.TCG_COMMON, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.GRASS,
        artist="Mitsuhiro Arita",
    )
    potion = build_card(
        base_set.id, id="base_set-101", name="Potion", number="101",
        rarity=CardRarity.TCG_RARE, supertype=CardSupertype.TRAINER,
        subtypes=CardSubtypes.ITEM, energy=CardEnergy.NONE,
        artist="Ken Sugimori",
    )
    secret = build_card(
        base_set.id, id="base_set-SV1", name="Shining Charizard", number="SV1",
        rarity=CardRarity.TCG_RARE, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.FIRE,
        is_secret=True, artist="Ken Sugimori",
    )
    charizard = build_card(
        holo_set.id, id="base_holo-4", name="Charizard", number="4",
        rarity=CardRarity.TCG_RARE_HOLO, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC | CardSubtypes.EX,
        energy=CardEnergy.FIRE | CardEnergy.COLORLESS,
        artist="Mitsuhiro Arita",
    )
    promo_card = build_card(
        promo_set.id, id="promo_set-1", name="Pikachu", number="1",
        rarity=CardRarity.TCG_BLACK_STAR_PROMO, supertype=CardSupertype.POKEMON,
        subtypes=CardSubtypes.BASIC, energy=CardEnergy.LIGHTNING,
        artist="Ken Sugimori",
    )
    cards = (pikachu, bulbasaur, potion, secret, charizard, promo_card)
    await persist(session, *cards)

    await persist(
        session,
        build_pokedex(pikachu.id, 25),
        build_pokedex(bulbasaur.id, 1),
        build_pokedex(secret.id, 6),
        build_pokedex(charizard.id, 6),
        build_pokedex(promo_card.id, 25),
    )

    # Every card gets a primary print; Charizard also gets two variants,
    # one of them flagged.
    prints = [build_print(card.id) for card in cards]
    prints.append(build_print(
        charizard.id, variant="1st Edition",
        flags=PrintFlags.CHASE, chance=0.1,
    ))
    prints.append(build_print(
        charizard.id, variant="Shadowless",
        flags=PrintFlags.ERROR | PrintFlags.PROMO, chance=0.4,
    ))
    await persist(session, *prints)

    return {
        "series":     series,
        "base":       base,
        "promo":      promo,
        "base_set":   base_set,
        "holo_set":   holo_set,
        "promo_set":  promo_set,
        "pikachu":    pikachu,
        "bulbasaur":  bulbasaur,
        "potion":     potion,
        "secret":     secret,
        "charizard":  charizard,
        "promo_card": promo_card,
    }


@pytest_asyncio.fixture
async def store(catalog, build) -> Catalog:
    """
    A built store over the `catalog` fixture.
    """
    return await build()
