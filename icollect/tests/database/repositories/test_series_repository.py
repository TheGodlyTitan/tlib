from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from database.errors import DeleteRestrictedError
from lib.enums import (
    SeriesCategory,
    SeriesEra,
)

from ..helpers import as_fields, ids
from ..factories import build_series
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
        SeriesRepository,
    )


# ── Lifecycle ─────────────────────────────────────────────────────────────────

class TestSeriesLifecycle(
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
    SeriesRepository against the shared repository contracts.
    """

    update_value = "Renamed Series"

    @pytest.fixture
    def repo(self, series_repo):
        return series_repo

    @pytest.fixture
    def make_row(self, make_series):
        return make_series

    @pytest.fixture
    def new_fields(self):
        def fields(**overrides) -> dict:
            return as_fields(build_series(**overrides))
        return fields

    @pytest.fixture
    def make_blocker(self, make_expansion):
        async def blocker(row) -> None:
            await make_expansion(series_id=row.id)
        return blocker

    @pytest.fixture
    async def related_row(self, series, make_expansion):
        await make_expansion(series_id=series.id)
        return series


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_series_declares_the_expected_tiers(
    series_repo: SeriesRepository,
) -> None:
    # The lifecycle is inherited, so what a repository *declares* is the
    # whole of its configuration — worth asserting directly.
    assert series_repo.ENTITY == "series"
    assert series_repo.RESTRICTED_BY == "expansions"
    assert series_repo.ORDER_BY == ("release_date",)
    assert series_repo.SEARCH_FIELDS == ("name", "id")


# ── Filters ───────────────────────────────────────────────────────────────────

async def test_get_by_era_returns_only_that_era(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    vintage = await make_series(era=SeriesEra.VINTAGE)
    await make_series(era=SeriesEra.MODERN)

    assert ids(await series_repo.get_by_era(SeriesEra.VINTAGE)) == {vintage.id}


async def test_get_by_era_returns_empty_when_nothing_matches(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    await make_series(era=SeriesEra.VINTAGE)

    assert await series_repo.get_by_era(SeriesEra.MODERN) == []


async def test_get_by_era_excludes_soft_deleted_series(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    # The soft-delete exclusion comes from _scope(), not from anything
    # written in get_by_era — this is what makes it unforgettable.
    removed = await make_series(era=SeriesEra.MODERN)
    await series_repo.soft_delete(removed.id)

    assert await series_repo.get_by_era(SeriesEra.MODERN) == []


async def test_get_by_category_returns_only_that_category(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    official = await make_series(category=SeriesCategory.OFFICIAL)
    await make_series(category=SeriesCategory.POCKET)

    result = await series_repo.get_by_category(SeriesCategory.OFFICIAL)

    assert ids(result) == {official.id}


async def test_get_by_category_excludes_soft_deleted_series(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    removed = await make_series(category=SeriesCategory.POCKET)
    await series_repo.soft_delete(removed.id)

    assert await series_repo.get_by_category(SeriesCategory.POCKET) == []


async def test_tcg_category_is_an_alias_of_official(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    # SeriesCategory.TCG is the deprecated spelling of OFFICIAL and
    # compares equal to it. Filtering by one must return rows stored
    # under the other — a filter test that treated them as two distinct
    # categories would pass for the wrong reason.
    assert SeriesCategory.TCG == SeriesCategory.OFFICIAL

    row = await make_series(category=SeriesCategory.OFFICIAL)

    assert ids(await series_repo.get_by_category(SeriesCategory.TCG)) == {row.id}


# ── Ordering ──────────────────────────────────────────────────────────────────

async def test_get_all_is_ordered_by_release_date(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    late   = await make_series(release_date=date(2020, 1, 1))
    early  = await make_series(release_date=date(1999, 1, 1))
    middle = await make_series(release_date=date(2010, 1, 1))

    result = await series_repo.get_all()

    assert [row.id for row in result] == [early.id, middle.id, late.id]


async def test_get_all_deleted_is_ordered_by_release_date(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    late  = await make_series(release_date=date(2020, 1, 1))
    early = await make_series(release_date=date(1999, 1, 1))
    await series_repo.soft_delete(late.id)
    await series_repo.soft_delete(early.id)

    result = await series_repo.get_all_deleted()

    assert [row.id for row in result] == [early.id, late.id]


async def test_filters_share_the_default_ordering(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    # ORDER_BY is applied by _fetch_where, so a filter method inherits
    # the ordering rather than restating it.
    late  = await make_series(release_date=date(2020, 1, 1))
    early = await make_series(release_date=date(1999, 1, 1))

    result = await series_repo.get_by_era(SeriesEra.VINTAGE)

    assert [row.id for row in result] == [early.id, late.id]


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_count_by_era_counts_only_that_era(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    await make_series(era=SeriesEra.VINTAGE)
    await make_series(era=SeriesEra.VINTAGE)
    await make_series(era=SeriesEra.MODERN)

    assert await series_repo.count_by_era(SeriesEra.VINTAGE) == 2


async def test_count_by_era_excludes_soft_deleted_series(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    await make_series(era=SeriesEra.VINTAGE)
    removed = await make_series(era=SeriesEra.VINTAGE)
    await series_repo.soft_delete(removed.id)

    assert await series_repo.count_by_era(SeriesEra.VINTAGE) == 1


async def test_count_by_category_counts_only_that_category(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    await make_series(category=SeriesCategory.OFFICIAL)
    await make_series(category=SeriesCategory.POCKET)
    await make_series(category=SeriesCategory.POCKET)

    assert await series_repo.count_by_category(SeriesCategory.POCKET) == 2


async def test_count_by_category_excludes_soft_deleted_series(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    removed = await make_series(category=SeriesCategory.POCKET)
    await series_repo.soft_delete(removed.id)

    assert await series_repo.count_by_category(SeriesCategory.POCKET) == 0


# ── Protected Delete ──────────────────────────────────────────────────────────

async def test_delete_succeeds_once_the_expansions_are_gone(
    series_repo: SeriesRepository,
    expansion_repo: ExpansionRepository,
    make_series,
    make_expansion,
) -> None:
    row = await make_series()
    expansion = await make_expansion(series_id=row.id)

    await expansion_repo.delete(expansion.id)
    await series_repo.delete(row.id)

    assert await series_repo.get(row.id) is None


async def test_soft_deleted_expansions_still_restrict_deleting_their_series(
    series_repo: SeriesRepository,
    expansion_repo: ExpansionRepository,
    make_series,
    make_expansion,
) -> None:
    # A soft delete leaves the row — and therefore its foreign key — in
    # place, so the RESTRICT still bites.
    row = await make_series()
    expansion = await make_expansion(series_id=row.id)
    await expansion_repo.soft_delete(expansion.id)

    with pytest.raises(DeleteRestrictedError):
        await series_repo.delete(row.id)


# ── Unique Constraints ────────────────────────────────────────────────────────

@pytest.mark.filterwarnings("ignore::sqlalchemy.exc.SAWarning")
async def test_create_rejects_a_duplicate_name(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    existing = await make_series()

    with pytest.raises(IntegrityError):
        await series_repo.create(**as_fields(build_series(name=existing.name)))


async def test_update_rejects_an_id_that_already_exists(
    series_repo: SeriesRepository,
    make_series,
) -> None:
    first, second = await make_series(), await make_series()

    with pytest.raises(IntegrityError):
        await series_repo.update(first.id, id=second.id)
