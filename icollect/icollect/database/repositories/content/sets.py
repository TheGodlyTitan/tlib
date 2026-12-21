from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.orm import selectinload

from database.models import (
    SetRarity,
    SetRow,
)
from ..repository import (
    SoftDeleteRepository,
    OwnedRowsRepository,
    SearchableRepository,
)

if TYPE_CHECKING:
    from typing import Iterable
    from lib.enums import CardRarity
    from lib.types import (
        ExpansionID,
        SetID,
    )
    from database.types import (
        SetRelation,
        RelationMap,
    )


class SetRepository(
    SoftDeleteRepository[SetRow, "SetID"],
    OwnedRowsRepository[SetRow, "SetID", SetRarity],
    SearchableRepository[SetRow],
):
    """
    Data access layer for SetRow models, and for the SetRarity
    rows they own.

    Sets are written by the sync pipeline via direct session upserts;
    the write methods here exist for admin tooling and tests. Most
    catalog lookups at runtime are served by Catalog.

    Rarities have no existence apart from their set, so they are never
    addressed on their own — `create` and `update` take them alongside
    the set's own columns, and a hard delete takes them with it. The
    mechanics of that come from `OwnedRowsRepository`; this class supplies
    only the row shape and the domain keyword.

    No business logic — raw data access only.
    """

    MODEL: ClassVar[type[SetRow]] = SetRow

    ENTITY:        ClassVar[str] = "set"
    RESTRICTED_BY: ClassVar[str] = "cards"

    CHILD:     ClassVar[type[SetRarity]] = SetRarity
    CHILD_KEY: ClassVar[str] = "set_id"

    SEARCH_FIELDS: ClassVar[tuple[str, ...]] = ("name", "id")

    RELATIONS: ClassVar[RelationMap] = {
        "rarities": lambda: selectinload(SetRow.rarities),
        "cards":    lambda: selectinload(SetRow.cards),
    }

    # ── Create ────────────────────────────────────────────────────────────────

    async def create(
        self,
        *,
        rarities: dict[CardRarity, float] | None = None,
        **fields,
    ) -> SetRow:
        """
        Insert a new set, along with any rarities given.

        Parameters
        ----------
        rarities : `dict[CardRarity, float]` | `None`
            Rarity to draw chance for this set. None and an empty dict
            both mean "no rarities".
        **fields
            Column values for the new set.

        Returns
        -------
        `SetRow`
            The newly created row.
        """
        row = await super().create(**fields)
        if rarities:
            self._add_owned(row.id, rarities)
            await self.session.flush()
        return row

    def _child_rows(
        self,
        parent_id: SetID,
        payload:   dict[CardRarity, float],
        /,
    ) -> Iterable[SetRarity]:
        """
        Build a set's SetRarity rows.

        Parameters
        ----------
        parent_id : `SetID`
            The set these rarities belong to.
        payload : `dict[CardRarity, float]`
            Rarity to draw chance.

        Returns
        -------
        `Iterable[SetRarity]`
            The rows to insert.
        """
        return [
            SetRarity(set_id=parent_id, rarity=rarity, chance=chance)
            for rarity, chance in payload.items()
        ]

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_by_expansion(
        self,
        expansion_id: ExpansionID,
        /, *,
        load:         list[SetRelation] | None = None,
    ) -> list[SetRow]:
        """
        Return all sets belonging to the given expansion.

        Parameters
        ----------
        expansion_id : `ExpansionID`
            The ID of the parent expansion.
        load : `list[SetRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[SetRow]`
            Matching sets, or an empty list.
        """
        return await self._fetch_where(
            SetRow.expansion_id == expansion_id, load=load
        )

    async def get_rarities(self, set_id: SetID, /) -> list[SetRarity]:
        """
        Return the rarities of a single set.

        Unfiltered by the set's own soft-delete state — a SetRarity has
        no `deleted_at` of its own, and hiding a soft-deleted set's
        rarities would make them unrecoverable on restore.

        Parameters
        ----------
        set_id : `SetID`
            The set to read rarities for.

        Returns
        -------
        `list[SetRarity]`
            The set's rarities, or an empty list.
        """
        return await self.get_owned(set_id)

    async def get_all_rarities(self) -> list[SetRarity]:
        """
        Return every rarity row across every set.

        Returns
        -------
        `list[SetRarity]`
            All rarities, or an empty list.
        """
        return await self.get_all_owned()

    # ── Update ────────────────────────────────────────────────────────────────

    async def update(
        self,
        id: SetID,
        /, *,
        rarities: dict[CardRarity, float] | None = None,
        **fields,
    ) -> SetRow | None:
        """
        Update a set's columns, and replace its rarities if given.

        Parameters
        ----------
        id : `SetID`
            The ID of the set to update.
        rarities : `dict[CardRarity, float]` | `None`
            Replacement rarity mapping. None leaves the existing
            rarities alone; an empty dict clears them.
        **fields
            Column values to set.

        Returns
        -------
        `SetRow` | `None`
            The updated row, or None if no visible set has that ID.
        """
        row = await super().update(id, **fields)
        if row is None:
            return None

        if rarities is not None:
            await self._replace_owned(id, rarities)
            await self.session.flush()

        return row

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_by_expansion(self, expansion_id: ExpansionID, /) -> int:
        """
        Return the number of sets in the given expansion.

        Parameters
        ----------
        expansion_id : `ExpansionID`
            The ID of the parent expansion.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(SetRow.expansion_id == expansion_id)
