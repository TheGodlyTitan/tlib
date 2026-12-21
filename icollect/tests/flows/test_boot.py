from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.repositories import (
    ExpansionRepository,
    SeriesRepository,
    PrintRepository,
    CardRepository,
    SetRepository,
)
from lib.enums import ContentScope

if TYPE_CHECKING:
    from .conftest import (
        Boot,
        Env,
    )


# `flow` by hand. The tier hook reads the fixtures a test resolves, and
# a flow resolves neither `session` nor `engine` — it builds a database
# of its own — so nothing it requests reports what this costs.
pytestmark = pytest.mark.flow


# ── The Sync ──────────────────────────────────────────────────────────────────

def test_the_boot_commits_the_shipped_catalog(booted: Boot) -> None:
    assert booted.report.committed is True
    assert booted.report.total_synced > 0


def test_the_boot_syncs_the_shipped_catalog_without_a_failure(
    booted: Boot,
) -> None:
    # The driver this suite came from recorded the opposite in a
    # comment — "the real content tree has pre-existing per-card and
    # per-series data issues ... tolerated today" — and never checked.
    # It syncs clean, so this is the assertion that keeps it clean.
    assert booted.report.failures == []
    assert booted.report.warnings == []


def test_the_boot_writes_every_scope_of_the_catalog(booted: Boot) -> None:
    written = {
        scope
        for scope, stats in booted.report.stats.items()
        if stats.created or stats.updated
    }

    assert written == set(ContentScope)


# ── The Catalog ───────────────────────────────────────────────────────────────

async def test_the_catalog_holds_a_row_for_everything_the_sync_wrote(
    booted: Boot,
    env:    Env,
) -> None:
    # The two halves of the boot cross-checked against each other: the
    # sync wrote rows and the builder projected them, and a projection
    # that quietly drops a table is what this catches.
    catalog = booted.store

    async with env.database.get_session() as session:
        counts = (
            await SeriesRepository(session).count(),
            await ExpansionRepository(session).count(),
            await SetRepository(session).count(),
            await CardRepository(session).count(),
            await PrintRepository(session).count(),
        )

    assert counts == (
        len(catalog.series_list),
        len(catalog.expansion_list),
        len(catalog.set_list),
        len(catalog.card_list),
        len(catalog.print_list),
    )


def test_every_catalogued_print_resolves_to_its_card_and_set(
    booted: Boot,
) -> None:
    catalog = booted.store
    orphans = [
        print_.id
        for print_ in catalog.print_list
        if catalog.card(print_.card_id) is None
        or catalog.set(print_.set_id) is None
    ]

    assert orphans == []


def test_every_catalogued_card_is_the_one_served_by_its_own_id(
    booted: Boot,
) -> None:
    catalog    = booted.store
    mismatched = [
        card.id
        for card in catalog.card_list
        if catalog.card(card.id) is not card
    ]

    assert mismatched == []


# ── The Pools ─────────────────────────────────────────────────────────────────

def test_the_boot_builds_every_pool_the_config_names(booted: Boot) -> None:
    assert booted.pools.pool_count == len(booted.config.pools.definitions)


def test_every_pool_draws_from_prints_the_catalog_holds(booted: Boot) -> None:
    # A pool naming a print the catalog cannot serve is the state
    # `DrawRoller` cannot survive, and only the real catalog can be
    # wrong about it.
    catalog = booted.store

    for pool_id in booted.pools.pool_ids:
        pool = booted.pools.get_pool(pool_id)

        assert pool.is_empty is False, pool_id
        assert all(
            catalog.print(print_id) is not None
            for print_id in pool.print_odds
        ), pool_id
