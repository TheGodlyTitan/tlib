from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from api.content import CatalogIntegrityError
from lib.enums import CardRarity

from tests.database.helpers import persist
from tests.database.factories import (
    build_print,
    build_card,
    build_set,
)

if TYPE_CHECKING:
    from database.types import AsyncSession


# The builder validates the graph it assembled, not the rows it read, so
# these provoke each problem through the database and then build.


# ── Missing Prints ────────────────────────────────────────────────────────────

async def test_a_card_with_no_prints_is_reported(
    session: AsyncSession,
    catalog,
    build,
) -> None:
    # A card nothing can be drawn as is a catalog authoring mistake, and
    # one worth finding at startup rather than in a draw handler.
    orphan = build_card(catalog["base_set"].id, id="base_set-999", number="999")
    await persist(session, orphan)

    with pytest.raises(CatalogIntegrityError) as raised:
        await build()

    assert any("has no prints" in p for p in raised.value.problems)
    assert any("base_set-999" in p for p in raised.value.problems)


async def test_a_card_with_only_variant_prints_is_reported(
    session: AsyncSession,
    catalog,
    build,
) -> None:
    # v1's `primary_print` was a bare `next(...)` typed as returning
    # Print — this catalog made it raise StopIteration from inside
    # a property. Now it is caught at build time and returns None after.
    card = build_card(catalog["base_set"].id, id="base_set-888", number="888")
    await persist(session, card)
    await persist(session, build_print(card.id, variant="Holofoil"))

    with pytest.raises(CatalogIntegrityError) as raised:
        await build()

    assert any("no primary" in p for p in raised.value.problems)


# ── Unconfigured Rarities ─────────────────────────────────────────────────────

async def test_a_card_at_an_unconfigured_rarity_is_reported(
    session: AsyncSession,
    catalog,
    build,
) -> None:
    # The set declares chances for COMMON and RARE only. A card at
    # HYPER_RARE can never be drawn from it — silently, in v1.
    card = build_card(
        catalog["base_set"].id, id="base_set-777", number="777",
        rarity=CardRarity.TCG_HYPER_RARE,
    )
    await persist(session, card)
    await persist(session, build_print(card.id))

    with pytest.raises(CatalogIntegrityError) as raised:
        await build()

    assert any("unconfigured" in p for p in raised.value.problems)
    assert any("tcg_hyper_rare" in p for p in raised.value.problems)


# ── Missing Primary Set ───────────────────────────────────────────────────────

async def test_an_expansion_of_only_subsets_is_reported(
    session: AsyncSession,
    catalog,
    build,
) -> None:
    # v1's `primary_set` was also a bare `next(...)`.
    from tests.database.factories import build_expansion

    expansion = build_expansion(
        catalog["series"].id, id="subsonly", name="Subsets Only", code="SO",
    )
    await persist(session, expansion)
    await persist(session, build_set(expansion.id, id="sub_a", is_subset=True))

    with pytest.raises(CatalogIntegrityError) as raised:
        await build()

    assert any("no primary" in p and "subsonly" in p
               for p in raised.value.problems)


# ── Reporting ─────────────────────────────────────────────────────────────────

async def test_every_problem_is_reported_together(
    session: AsyncSession,
    catalog,
    build,
) -> None:
    # An author fixing a catalog wants the whole list, not the first
    # problem followed by another build.
    await persist(
        session,
        build_card(catalog["base_set"].id, id="base_set-901", number="901"),
        build_card(catalog["base_set"].id, id="base_set-902", number="902"),
        build_card(catalog["base_set"].id, id="base_set-903", number="903"),
    )

    with pytest.raises(CatalogIntegrityError) as raised:
        await build()

    assert len(raised.value.problems) == 3
    assert "3 integrity check(s)" in str(raised.value)


async def test_a_lenient_build_returns_the_store_anyway(
    session: AsyncSession,
    catalog,
    build,
    lenient_settings: dict,
) -> None:
    # Useful while a catalog is still being authored: the problems are
    # logged, and the catalog still comes up.
    orphan = build_card(catalog["base_set"].id, id="base_set-904", number="904")
    await persist(session, orphan)

    store = await build(lenient_settings)

    assert store.card("base_set-904") is not None
    assert store.card("base_set-904").prints == ()
    assert store.card("base_set-904").primary_print is None


async def test_validation_can_be_turned_off(
    session: AsyncSession,
    catalog,
    build,
) -> None:
    orphan = build_card(catalog["base_set"].id, id="base_set-905", number="905")
    await persist(session, orphan)

    store = await build({
        "measure_size":    False,
        "check_integrity": False,
    })

    assert store.card("base_set-905") is not None


async def test_a_sound_catalog_reports_nothing(store) -> None:
    # The fixture catalog builds under strict validation, which is the
    # assertion — `store` would have raised otherwise.
    assert store.card_stats.total == 6


# ── Size Measurement ──────────────────────────────────────────────────────────

async def test_size_is_measured_when_asked(catalog, build) -> None:
    store = await build({
        "measure_size":    True,
        "check_integrity": True,
    })

    assert store.size_mb is not None
    assert store.size_mb > 0


async def test_the_summary_logs_without_error(catalog, build, caplog) -> None:
    import logging

    store = await build({
        "measure_size":    False,
        "check_integrity": True,
    })

    with caplog.at_level(logging.DEBUG, logger="api.content.catalog.store"):
        store.log_summary(warn_above_mb=0.0)

    assert "CATALOG CACHE" in caplog.text
    assert "CARDS" in caplog.text
