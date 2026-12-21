from __future__ import annotations
from typing import TYPE_CHECKING
import logging

import pytest

from pools import (
    UnknownPoolError,
    EmptyPoolError,
    PoolManager,
    PoolsConfig,
    RateWalker,
)

from .conftest import DRAWABLE_PRINTS

if TYPE_CHECKING:
    from api.content import Catalog


@pytest.fixture
def two_pools(config) -> PoolsConfig:
    """
    Two pools, filtered differently.
    """
    return config(
        definitions = [
            {"id": "drawpool", "exclude": {"flags": ["promo", "error"]}},
            {"id": "pitypool",
             "include": {"rarities": ["tcg_rare", "tcg_rare_holo"]}},
        ],
    )


# ── Building ──────────────────────────────────────────────────────────────────

async def test_every_definition_becomes_a_pool(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    manager = PoolManager.build(store, two_pools)

    assert manager.pool_ids == ("drawpool", "pitypool")
    assert manager.pool_count == 2
    assert "drawpool" in manager


async def test_a_built_pool_holds_the_walk_it_was_built_from(
    store: Catalog, config,
) -> None:
    manager = PoolManager.build(store, config(definitions=[{"id": "all"}]))

    pool = manager.get_pool("all")

    assert pool.print_count == DRAWABLE_PRINTS
    assert pool.total_odds == pytest.approx(1.0)


async def test_a_pool_is_filtered_by_its_own_definition(
    store: Catalog, two_pools: PoolsConfig, print_ids,
) -> None:
    manager = PoolManager.build(store, two_pools)

    assert print_ids(manager.get_pool("pitypool")) == {"core-3", "holo-4"}


async def test_no_definitions_builds_no_pools(
    store: Catalog, config,
) -> None:
    manager = PoolManager.build(store, config())

    assert manager.pool_count == 0
    assert manager.pool_ids == ()


async def test_a_strictly_validated_empty_pool_fails_the_build(
    store: Catalog, config,
) -> None:
    empty = config(
        strict_validation = True,
        definitions = [{"id": "impossible", "include": {"artists": ["Nobody"]}}],
    )

    with pytest.raises(EmptyPoolError) as raised:
        PoolManager.build(store, empty)

    assert raised.value.pool_id == "impossible"


async def test_each_definition_is_walked_exactly_once(
    store: Catalog, two_pools: PoolsConfig, monkeypatch,
) -> None:
    # A build walks each definition once and nothing else. v1 had a walker
    # inside the builder and another inside the reporter, so a reporting
    # pool walked the whole catalog twice over at startup.
    walked: list[str] = []
    original = RateWalker.walk

    def record(self, defn):
        walked.append(defn.id)
        return original(self, defn)

    monkeypatch.setattr(RateWalker, "walk", record)

    PoolManager.build(store, two_pools)

    assert walked == ["drawpool", "pitypool"]


async def test_the_build_logs_what_it_built(
    store: Catalog, two_pools: PoolsConfig, caplog,
) -> None:
    with caplog.at_level(logging.DEBUG, logger="pools.manager"):
        PoolManager.build(store, two_pools)

    assert "Built 2 pool(s)" in caplog.text
    assert "drawpool, pitypool" in caplog.text


# ── Access ────────────────────────────────────────────────────────────────────

async def test_an_unknown_pool_names_the_ones_that_exist(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    # v1 let a bare KeyError out, holding only the id that missed.
    manager = PoolManager.build(store, two_pools)

    with pytest.raises(UnknownPoolError) as raised:
        manager.get_pool("nope")

    assert raised.value.pool_id == "nope"
    assert set(raised.value.known) == {"drawpool", "pitypool"}
    assert "'drawpool'" in str(raised.value)


async def test_a_pools_definition_is_reachable(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    manager = PoolManager.build(store, two_pools)

    assert manager.definition("pitypool").include is not None


async def test_an_unknown_definition_raises(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    manager = PoolManager.build(store, two_pools)

    with pytest.raises(UnknownPoolError):
        manager.definition("nope")


# ── Reports ───────────────────────────────────────────────────────────────────

async def test_a_build_reports_on_nothing(
    store: Catalog, two_pools: PoolsConfig, caplog,
) -> None:
    # v2 reported on every pool asking for one during startup. A report is
    # now an admin's request, so a build must not produce one.
    with caplog.at_level(logging.DEBUG, logger="pools.reports"):
        PoolManager.build(store, two_pools)

    assert "Generated report" not in caplog.text


async def test_a_report_can_be_generated_on_demand(
    store: Catalog, config,
) -> None:
    manager = PoolManager.build(store, config(
        definitions = [{"id": "drawpool"}],
    ))

    report = manager.generate_report("drawpool")

    assert report.print_count == 8
    assert report.prints.startswith("Print ID")


async def test_an_on_demand_report_for_an_unknown_pool_raises(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    manager = PoolManager.build(store, two_pools)

    with pytest.raises(UnknownPoolError):
        manager.generate_report("nope")


# ── Rebuilding ────────────────────────────────────────────────────────────────

async def test_rebuilding_replaces_a_pool(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    # v1's manager held its builder as a field and never used it again, so
    # a pool could only ever be built during startup.
    manager = PoolManager.build(store, two_pools)
    before = manager.get_pool("drawpool")

    manager.rebuild("drawpool")
    after = manager.get_pool("drawpool")

    assert after is not before
    assert after.print_odds == before.print_odds


async def test_rebuilding_everything_keeps_every_pool(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    manager = PoolManager.build(store, two_pools)

    manager.rebuild()

    assert manager.pool_ids == ("drawpool", "pitypool")


async def test_rebuilding_an_unknown_pool_raises(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    manager = PoolManager.build(store, two_pools)

    with pytest.raises(UnknownPoolError):
        manager.rebuild("nope")


# ── The pool map ──────────────────────────────────────────────────────────────

async def test_every_pool_is_reachable_at_once(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    manager = PoolManager.build(store, two_pools)

    assert set(manager.pools) == {"drawpool", "pitypool"}
    assert manager.pools["drawpool"] is manager.get_pool("drawpool")


async def test_the_pool_map_is_read_only(
    store: Catalog, two_pools: PoolsConfig,
) -> None:
    # Rebuilding is the manager's job; nothing outside it replaces entries.
    manager = PoolManager.build(store, two_pools)

    with pytest.raises(TypeError):
        manager.pools["drawpool"] = None  # type: ignore[index]
