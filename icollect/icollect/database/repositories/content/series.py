from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.orm import selectinload

from database.models import SeriesRow
from ..repository import (
    SoftDeleteRepository,
    SearchableRepository,
)

if TYPE_CHECKING:
    from lib.types import SeriesID
    from lib.enums import (
        SeriesCategory,
        SeriesEra,
    )
    from database.types import (
        SeriesRelation,
        RelationMap,
    )


class SeriesRepository(
    SoftDeleteRepository[SeriesRow, "SeriesID"],
    SearchableRepository[SeriesRow],
):
    """
    Data access layer for SeriesRow models.

    SeriesRow are written by the sync pipeline via direct session
    upserts; the write methods inherited here exist for admin tooling
    and tests. Most catalog lookups at runtime are served by Catalog —
    this repository is the sanctioned DB fallback for cache rebuilds,
    detail views and admin.

    The lifecycle (create, read, update, soft delete, restore, hard
    delete, count, search) comes from the base tiers. Only the
    series-specific filters live here.

    No business logic — raw data access only.
    """

    MODEL: ClassVar[type[SeriesRow]] = SeriesRow

    ENTITY:        ClassVar[str] = "series"
    RESTRICTED_BY: ClassVar[str] = "expansions"

    ORDER_BY:      ClassVar[tuple[str, ...]] = ("release_date",)
    SEARCH_FIELDS: ClassVar[tuple[str, ...]] = ("name", "id")

    RELATIONS: ClassVar[RelationMap] = {
        "expansions": lambda: selectinload(SeriesRow.expansions),
    }

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_by_category(
        self,
        category: SeriesCategory,
        /, *,
        load:     list[SeriesRelation] | None = None,
    ) -> list[SeriesRow]:
        """
        Return all series of the given category.

        Parameters
        ----------
        category : `SeriesCategory`
            The category to filter by.
        load : `list[SeriesRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[SeriesRow]`
            Matching series ordered by release date, or an empty list.
        """
        return await self._fetch_where(SeriesRow.category == category, load=load)

    async def get_by_era(
        self,
        era:  SeriesEra,
        /, *,
        load: list[SeriesRelation] | None = None,
    ) -> list[SeriesRow]:
        """
        Return all series of the given era.

        Parameters
        ----------
        era : `SeriesEra`
            The era to filter by.
        load : `list[SeriesRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[SeriesRow]`
            Matching series ordered by release date, or an empty list.
        """
        return await self._fetch_where(SeriesRow.era == era, load=load)

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_by_category(self, category: SeriesCategory, /) -> int:
        """
        Return the number of series of the given category.

        Parameters
        ----------
        category : `SeriesCategory`
            The category to filter by.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(SeriesRow.category == category)

    async def count_by_era(self, era: SeriesEra, /) -> int:
        """
        Return the number of series of the given era.

        Parameters
        ----------
        era : `SeriesEra`
            The era to filter by.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(SeriesRow.era == era)
