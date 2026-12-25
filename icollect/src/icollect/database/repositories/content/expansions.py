from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.orm import selectinload

from database.models import ExpansionRow
from ..repository import (
    SoftDeleteRepository,
    SearchableRepository,
)

if TYPE_CHECKING:
    from lib.types import (
        ExpansionID,
        SeriesID,
    )
    from lib.enums import ExpansionType
    from database.types import (
        ExpansionRelation,
        RelationMap,
    )


class ExpansionRepository(
    SoftDeleteRepository[ExpansionRow, "ExpansionID"],
    SearchableRepository[ExpansionRow],
):
    """
    Data access layer for ExpansionRow models.

    Expansions are written by the sync pipeline via direct session
    upserts; the write methods inherited here exist for admin tooling
    and tests. Most catalog lookups at runtime are served by Catalog.

    The lifecycle comes from the base tiers. Only the expansion-specific
    filters live here.

    No business logic — raw data access only.
    """

    MODEL: ClassVar[type[ExpansionRow]] = ExpansionRow

    ENTITY:        ClassVar[str] = "expansion"
    RESTRICTED_BY: ClassVar[str] = "sets"

    ORDER_BY:      ClassVar[tuple[str, ...]] = ("release_date",)
    SEARCH_FIELDS: ClassVar[tuple[str, ...]] = ("name", "id")

    RELATIONS: ClassVar[RelationMap] = {
        "sets":   lambda: selectinload(ExpansionRow.sets),
        "series": lambda: selectinload(ExpansionRow.series),
    }

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_by_series(
        self,
        series_id: SeriesID,
        /, *,
        load:      list[ExpansionRelation] | None = None,
    ) -> list[ExpansionRow]:
        """
        Return all expansions belonging to the given series.

        Parameters
        ----------
        series_id : `SeriesID`
            The ID of the parent series.
        load : `list[ExpansionRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[ExpansionRow]`
            Matching expansions ordered by release date, or an empty
            list.
        """
        return await self._fetch_where(
            ExpansionRow.series_id == series_id, load=load
        )

    async def get_by_type(
        self,
        type: ExpansionType,
        /, *,
        load: list[ExpansionRelation] | None = None,
    ) -> list[ExpansionRow]:
        """
        Return all expansions of the given type, across all series.

        Parameters
        ----------
        type : `ExpansionType`
            The expansion type to filter by.
        load : `list[ExpansionRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[ExpansionRow]`
            Matching expansions ordered by release date, or an empty
            list.
        """
        return await self._fetch_where(ExpansionRow.type == type, load=load)

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_by_series(self, series_id: SeriesID, /) -> int:
        """
        Return the number of expansions in the given series.

        Parameters
        ----------
        series_id : `SeriesID`
            The ID of the parent series.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(ExpansionRow.series_id == series_id)

    async def count_by_type(self, type: ExpansionType, /) -> int:
        """
        Return the number of expansions of the given type.

        Parameters
        ----------
        type : `ExpansionType`
            The expansion type to filter by.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(ExpansionRow.type == type)
