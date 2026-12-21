from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from api.content import (
    CatalogBuilder,
    ContentService,
)
from api.content.live import publish_catalog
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
    build_pokedex,
    build_series,
    build_print,
    build_card,
    build_set,
)

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.content import Catalog


# These three fixtures serve `test_find.py` and `test_require.py`, the
# two modules whose subject is a `ContentService` over real rows. They
# are named `seeded`, `snapshot` and `content` rather than `catalog`,
# `store` and `service`, because all three of those names already mean
# something else nearby: `catalog/conftest.py` builds a different
# `catalog` dict and a different `store`, and `test_service.py` has a
# `service` over doubles.
#
# There is no pool manager and no double here. The suite runs against
# the real schema on in-memory SQLite with `engine` and `session` from
# the root conftest, because both halves of what these modules pin want
# the real thing. A `require_*` miss queries the database. And
# `find_cards` reads a `Catalog` the real builder assembled from those
# same rows, so a keyword `as_filters` renders is checked against the
# signature that actually receives it rather than against a store
# handed whatever the test wanted to say.
#
# `snapshot` therefore builds over the rows `seeded` persists, skipping
# its integrity check: the seven cards carry one print between them and
# their two sets configure no rarities, and a strict build demands
# both. Neither has anything to do with what these modules pin.


# ── The Rows ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def seeded(session: AsyncSession) -> dict:
    """
    Seven cards over two series, spanning every filter `CardQuery` sets.

    Built in one order so the ids run `card_1` to `card_7` and their
    collector numbers run with them. Both the snapshot's `card_list`
    and a container's own `cards` tuple then land in creation order,
    which is what makes paging predictable: a page boundary that moved
    would otherwise be indistinguishable from a row arriving in a
    different order.

    Returns
    -------
    `dict`
        The persisted rows, keyed for the tests to reach into.
    """
    vintage = build_series(name="Original", era=SeriesEra.VINTAGE)
    modern  = build_series(name="Scarlet", era=SeriesEra.MODERN)
    await persist(session, vintage, modern)

    old_expansion = build_expansion(vintage.id, name="Base")
    new_expansion = build_expansion(modern.id, name="Paldea")
    await persist(session, old_expansion, new_expansion)

    base   = build_set(old_expansion.id, name="Base Set")
    jungle = build_set(new_expansion.id, name="Jungle")
    await persist(session, base, jungle)

    pikachu = build_card(
        base.id, name="Pikachu", rarity=CardRarity.TCG_COMMON,
        artist="Atsuko", energy=CardEnergy.LIGHTNING,
        subtypes=CardSubtypes.BASIC,
    )
    raichu = build_card(
        base.id, name="Raichu", rarity=CardRarity.TCG_RARE,
        artist="Atsuko", energy=CardEnergy.LIGHTNING,
        subtypes=CardSubtypes.BASIC,
    )
    bulbasaur = build_card(
        base.id, name="Bulbasaur", rarity=CardRarity.TCG_COMMON,
        artist="Mitsuhiro", energy=CardEnergy.GRASS,
        subtypes=CardSubtypes.BASIC,
    )
    charizard = build_card(
        base.id, name="Charizard", rarity=CardRarity.TCG_RARE_HOLO,
        artist="Mitsuhiro", energy=CardEnergy.FIRE,
        subtypes=CardSubtypes.BASIC | CardSubtypes.EX,
    )
    secret = build_card(
        base.id, name="Secret Pikachu", rarity=CardRarity.TCG_COMMON,
        artist="Atsuko", energy=CardEnergy.LIGHTNING,
        subtypes=CardSubtypes.BASIC, is_secret=True,
    )
    potion = build_card(
        jungle.id, name="Potion", rarity=CardRarity.TCG_COMMON,
        artist="Ken", energy=CardEnergy.NONE,
        subtypes=CardSubtypes.ITEM, supertype=CardSupertype.TRAINER,
    )
    jolteon = build_card(
        jungle.id, name="Jolteon", rarity=CardRarity.TCG_RARE,
        artist="Ken", energy=CardEnergy.LIGHTNING,
        subtypes=CardSubtypes.BASIC,
    )
    cards = (pikachu, raichu, bulbasaur, charizard, secret, potion, jolteon)
    await persist(session, *cards)

    await persist(
        session,
        build_pokedex(pikachu.id, 25),
        build_pokedex(raichu.id, 26),
        build_pokedex(bulbasaur.id, 1),
    )

    await persist(session, build_print(charizard.id))

    return {
        "vintage":       vintage,
        "modern":        modern,
        "old_expansion": old_expansion,
        "new_expansion": new_expansion,
        "base":          base,
        "jungle":        jungle,
        "pikachu":       pikachu,
        "raichu":        raichu,
        "bulbasaur":     bulbasaur,
        "charizard":     charizard,
        "secret":        secret,
        "potion":        potion,
        "jolteon":       jolteon,
        "cards":         cards,
    }


# ── The Snapshot ──────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def snapshot(seeded: dict, session: AsyncSession) -> Catalog:
    """A `Catalog` built over the `seeded` rows, integrity unchecked."""
    builder = CatalogBuilder(
        session,
        measure_size    = False,
        check_integrity = False,
    )
    return await builder.build()


# ── The Service ───────────────────────────────────────────────────────────────

@pytest.fixture
def content(snapshot: Catalog, session: AsyncSession) -> ContentService:
    """
    A `ContentService` over the test session, with `snapshot` published.

    Publishing is how the service reaches a catalog at all: it reads the
    live one per call rather than being handed one. The root conftest's
    autouse reset puts the previous catalog back afterwards.
    """
    publish_catalog(snapshot)

    return ContentService(session, config=None)
