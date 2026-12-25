from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.orm import selectinload

from database.models import PrintRow
from ..repository import SoftDeleteRepository

if TYPE_CHECKING:
    from lib.types import (
        PrintID,
        CardID,
    )
    from lib.enums import PrintFlags
    from database.types import (
        PrintRelation,
        RelationMap,
    )


class PrintRepository(SoftDeleteRepository[PrintRow, "PrintID"]):
    """
    Data access layer for PrintRow models.

    Prints are written by the sync pipeline via direct session upserts;
    the write methods inherited here exist for admin tooling and tests.
    Most catalog lookups at runtime are served by Catalog.

    Not searchable — a print has no name of its own, only a variant
    label shared across thousands of rows. `SearchableRepository` is a
    sibling of `SoftDeleteRepository` rather than its parent precisely
    so this class can soft-delete without pretending to be searchable.

    The primary print is the one whose ID equals its card's ID; because
    the ID is the primary key, a card structurally cannot have two.

    No business logic — raw data access only.
    """

    MODEL: ClassVar[type[PrintRow]] = PrintRow

    ENTITY:        ClassVar[str] = "print"
    RESTRICTED_BY: ClassVar[str] = "copies"

    RELATIONS: ClassVar[RelationMap] = {
        "card": lambda: selectinload(PrintRow.card),
    }

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_primary(
        self,
        card_id: CardID,
        /, *,
        load:    list[PrintRelation] | None = None,
    ) -> PrintRow | None:
        """
        Return a card's primary print — the one whose ID is the card's.

        Parameters
        ----------
        card_id : `CardID`
            The card whose primary print to retrieve.
        load : `list[PrintRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `PrintRow` | `None`
            The primary print, or None if the card has none.
        """
        return await self.get(card_id, load=load)

    async def get_all_primary(
        self,
        *,
        load: list[PrintRelation] | None = None,
    ) -> list[PrintRow]:
        """
        Return the primary print of every card.

        Parameters
        ----------
        load : `list[PrintRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[PrintRow]`
            Every print with no variant, or an empty list.
        """
        return await self._fetch_where(PrintRow.variant.is_(None), load=load)

    async def get_by_card(
        self,
        card_id: CardID,
        /, *,
        load:    list[PrintRelation] | None = None,
    ) -> list[PrintRow]:
        """
        Return every print of the given card, primary and variant.

        Parameters
        ----------
        card_id : `CardID`
            The parent card.
        load : `list[PrintRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[PrintRow]`
            Matching prints, or an empty list.
        """
        return await self._fetch_where(PrintRow.card_id == card_id, load=load)

    async def get_by_variant(
        self,
        variant: str | None,
        /, *,
        load:    list[PrintRelation] | None = None,
    ) -> list[PrintRow]:
        """
        Return every print of the given variant, across all cards.

        Parameters
        ----------
        variant : `str` | `None`
            The variant label to filter by. None matches the primary
            prints, which carry no variant.
        load : `list[PrintRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[PrintRow]`
            Matching prints, or an empty list.
        """
        return await self._fetch_where(PrintRow.variant == variant, load=load)

    async def get_by_flags(
        self,
        flags: PrintFlags,
        /, *,
        load:  list[PrintRelation] | None = None,
    ) -> list[PrintRow]:
        """
        Return every print sharing at least one bit with `flags`.

        Parameters
        ----------
        flags : `PrintFlags`
            The bitmask to test against. `PrintFlags.NONE` is zero and
            therefore matches nothing.
        load : `list[PrintRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[PrintRow]`
            Matching prints, or an empty list.
        """
        return await self._fetch_where(
            PrintRow.flags.op("&")(flags) != 0, load=load
        )

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_by_card(self, card_id: CardID, /) -> int:
        """
        Return the number of prints belonging to the given card.

        Parameters
        ----------
        card_id : `CardID`
            The parent card.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(PrintRow.card_id == card_id)

    async def count_by_variant(self, variant: str | None, /) -> int:
        """
        Return the number of prints of the given variant.

        Parameters
        ----------
        variant : `str` | `None`
            The variant label. None counts the primary prints.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(PrintRow.variant == variant)

    async def count_by_flags(self, flags: PrintFlags, /) -> int:
        """
        Return the number of prints sharing at least one bit with
        `flags`.

        Parameters
        ----------
        flags : `PrintFlags`
            The bitmask to test against.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(PrintRow.flags.op("&")(flags) != 0)
