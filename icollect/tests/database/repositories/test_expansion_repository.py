from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date

import pytest

from database.errors import DeleteRestrictedError
from lib.enums import ExpansionType

from ..helpers import as_fields, ids
from ..factories import build_expansion
from ..contracts import (
    SoftDeleteContract,
    HardDeleteContract,
    RelationContract,
    CreateContract,
    SearchContract,
    UpdateContract,
    CountContract,
    ReadContract,
)

if TYPE_CHECKING:
    from database.repositories.content import (
        ExpansionRepository,
        SetRepository,
    )


# ── Lifecycle ─────────────────────────────────────────────────────────────────

class TestExpansionLifecycle(
    CreateContract,
    ReadContract,
    UpdateContract,
    SoftDeleteContract,
    HardDeleteContract,
    CountContract,
    SearchContract,
    RelationContract,
):
    """
    ExpansionRepository against the shared repository contracts.
    """

    update_value = "Renamed Expansion"

    @pytest.fixture
    def repo(self, expansion_repo):
        return expansion_repo

    @pytest.fixture
    def make_row(self, make_expansion):
        return make_expansion

    @pytest.fixture
    def new_fields(self, series):
        def fields(**overrides) -> dict:
            return as_fields(build_expansion(series.id, **overrides))
        return fields

    @pytest.fixture
    def make_blocker(self, make_set):
        async def blocker(row) -> None:
            await make_set(expansion_id=row.id)
        return blocker

    @pytest.fixture
    async def related_row(self, expansion, make_set):
        await make_set(expansion_id=expansion.id)
        return expansion


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_expansion_declares_the_expected_tiers(
    expansion_repo: ExpansionRepository,
) -> None:
    assert expansion_repo.ENTITY == "expansion"
    assert expansion_repo.RESTRICTED_BY == "sets"
    assert expansion_repo.ORDER_BY == ("release_date",)
    assert expansion_repo.SEARCH_FIELDS == ("name", "id")


# ── Filters ───────────────────────────────────────────────────────────────────

async def test_get_by_series_returns_only_that_series(
    expansion_repo: ExpansionRepository,
    make_series,
    make_expansion,
) -> None:
    other = await make_series()
    mine  = await make_expansion()
    await make_expansion(series_id=other.id)

    assert ids(await expansion_repo.get_by_series(mine.series_id)) == {mine.id}


async def test_get_by_series_excludes_soft_deleted_expansions(
    expansion_repo: ExpansionRepository,
    make_expansion,
) -> None:
    removed = await make_expansion()
    await expansion_repo.soft_delete(removed.id)

    assert await expansion_repo.get_by_series(removed.series_id) == []


async def test_get_by_series_returns_empty_for_an_unknown_series(
    expansion_repo: ExpansionRepository,
    make_expansion,
) -> None:
    await make_expansion()

    assert await expansion_repo.get_by_series("does-not-exist") == []


async def test_get_by_type_returns_only_that_type(
    expansion_repo: ExpansionRepository,
    make_expansion,
) -> None:
    promo = await make_expansion(type=ExpansionType.PROMO)
    await make_expansion(type=ExpansionType.REGULAR)

    assert ids(await expansion_repo.get_by_type(ExpansionType.PROMO)) == {promo.id}


async def test_get_by_type_excludes_soft_deleted_expansions(
    expansion_repo: ExpansionRepository,
    make_expansion,
) -> None:
    removed = await make_expansion(type=ExpansionType.PROMO)
    await expansion_repo.soft_delete(removed.id)

    assert await expansion_repo.get_by_type(ExpansionType.PROMO) == []


# ── Ordering ──────────────────────────────────────────────────────────────────

async def test_get_all_is_ordered_by_release_date(
    expansion_repo: ExpansionRepository,
    make_expansion,
) -> None:
    # Previously get_all_expansions was the one read on this repository
    # with no ordering, while its siblings had it. ORDER_BY is declared
    # once now, so the inconsistency is gone.
    late  = await make_expansion(release_date=date(2020, 1, 1))
    early = await make_expansion(release_date=date(1999, 1, 1))

    result = await expansion_repo.get_all()

    assert [row.id for row in result] == [early.id, late.id]


async def test_filters_share_the_default_ordering(
    expansion_repo: ExpansionRepository,
    series,
    make_expansion,
) -> None:
    late  = await make_expansion(release_date=date(2020, 1, 1))
    early = await make_expansion(release_date=date(1999, 1, 1))

    result = await expansion_repo.get_by_series(series.id)

    assert [row.id for row in result] == [early.id, late.id]


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_count_by_series_counts_only_that_series(
    expansion_repo: ExpansionRepository,
    series,
    make_series,
    make_expansion,
) -> None:
    other = await make_series()
    await make_expansion()
    await make_expansion()
    await make_expansion(series_id=other.id)

    assert await expansion_repo.count_by_series(series.id) == 2


async def test_count_by_series_excludes_soft_deleted_expansions(
    expansion_repo: ExpansionRepository,
    series,
    make_expansion,
) -> None:
    await make_expansion()
    removed = await make_expansion()
    await expansion_repo.soft_delete(removed.id)

    assert await expansion_repo.count_by_series(series.id) == 1


async def test_count_by_type_counts_only_that_type(
    expansion_repo: ExpansionRepository,
    make_expansion,
) -> None:
    await make_expansion(type=ExpansionType.PROMO)
    await make_expansion(type=ExpansionType.PROMO)
    await make_expansion(type=ExpansionType.REGULAR)

    assert await expansion_repo.count_by_type(ExpansionType.PROMO) == 2


async def test_count_by_type_excludes_soft_deleted_expansions(
    expansion_repo: ExpansionRepository,
    make_expansion,
) -> None:
    removed = await make_expansion(type=ExpansionType.PROMO)
    await expansion_repo.soft_delete(removed.id)

    assert await expansion_repo.count_by_type(ExpansionType.PROMO) == 0


# ── Protected Delete ──────────────────────────────────────────────────────────

async def test_delete_succeeds_once_the_sets_are_gone(
    expansion_repo: ExpansionRepository,
    set_repo: SetRepository,
    make_expansion,
    make_set,
) -> None:
    row = await make_expansion()
    child = await make_set(expansion_id=row.id)

    await set_repo.delete(child.id)
    await expansion_repo.delete(row.id)

    assert await expansion_repo.get(row.id) is None


async def test_soft_deleted_sets_still_restrict_deleting_their_expansion(
    expansion_repo: ExpansionRepository,
    set_repo: SetRepository,
    make_expansion,
    make_set,
) -> None:
    row = await make_expansion()
    child = await make_set(expansion_id=row.id)
    await set_repo.soft_delete(child.id)

    with pytest.raises(DeleteRestrictedError):
        await expansion_repo.delete(row.id)


# ── Cross-Series Isolation ────────────────────────────────────────────────────

async def test_expansions_can_share_a_name_across_series(
    expansion_repo: ExpansionRepository,
    make_series,
    make_expansion,
) -> None:
    # Unlike SeriesRow.name, ExpansionRow.name carries no UNIQUE
    # constraint — "Base Set" legitimately exists in more than one
    # series.
    other  = await make_series()
    first  = await make_expansion(name="Shared Name")
    second = await make_expansion(series_id=other.id, name="Shared Name")

    result = await expansion_repo.search("Shared Name")

    assert ids(result) == {first.id, second.id}


async def test_deleting_one_series_expansions_leaves_the_others(
    expansion_repo: ExpansionRepository,
    make_series,
    make_expansion,
) -> None:
    other  = await make_series()
    mine   = await make_expansion()
    theirs = await make_expansion(series_id=other.id)

    await expansion_repo.delete(mine.id)

    assert await expansion_repo.get(theirs.id) is not None
