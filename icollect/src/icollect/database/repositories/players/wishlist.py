from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy import delete

from ...models import WishlistEntry

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from typing import Collection
    from lib.types import (
        PlayerID,
        PrintID,
    )


__all__ = (
    "WishlistRepository",
)


class WishlistRepository(
    PlayerStateRepository[WishlistEntry]
):
    """
    Data access layer for WishlistEntry models — the prints a player is
    looking for, one row each.

    Keyed on `(player_id, print_id)`, so the player's ID is the leading
    half of the key rather than the whole of it. That rules out
    `_get_for`, which reads the single row a player has and would raise
    `MultipleResultsFound` here the moment somebody wished for two
    prints. `get_wishes` is the read instead.

    No upsert
    ---------
    Every other repository on this tier writes through `_upsert`,
    because a missing row means the zero value and a write has to mean
    "create it" as readily as "change it". A wish has no value to
    change: the row either exists or it does not. `set_card_wishes`
    therefore deletes and inserts rather than upserting, which also
    sidesteps `_upsert` returning a scalar from a `RETURNING` clause
    that a `DO NOTHING` conflict would leave empty.

    No business logic. The cap on how many wishes a player may hold,
    and which prints are eligible at all, belong to the service.
    """

    MODEL: ClassVar[type[WishlistEntry]] = WishlistEntry

    # Oldest first, so the page reads in the order the player built it.
    # `print_id` breaks the tie because one submit writes several rows
    # in the same instant and `created_at` alone would order them
    # arbitrarily between renders.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("created_at", "print_id")

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_wishes(self, player_id: PlayerID, /) -> list[WishlistEntry]:
        """
        Return every print a player is looking for.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `list[WishlistEntry]`
            The player's wishes, oldest first, or an empty list if they
            have none.
        """
        query = self._select().where(self._player_key == player_id)
        return await self._fetch_all(self._ordered(query))

    # ── Mutate ────────────────────────────────────────────────────────────────

    async def set_card_wishes(
        self,
        player_id:      PlayerID,
        card_print_ids: Collection[PrintID],
        chosen:         Collection[PrintID],
        /,
    ) -> None:
        """
        Reconcile a player's wishes across one card's prints.

        Deletes the player's rows for every print in `card_print_ids`,
        then inserts one row per print in `chosen`. Everything outside
        `card_print_ids` is left alone, so reconciling one card never
        disturbs another.

        The delete runs first, which is why the insert needs no
        conflict handling: a print in both sets is removed and written
        again rather than colliding with itself.

        Both statements are unflushed and share the caller's
        transaction, so a failure between them rolls back to the rows
        that were there before.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        card_print_ids : `Collection[PrintID]`
            Every print of the card being reconciled. An empty
            collection writes `chosen` and deletes nothing.
        chosen : `Collection[PrintID]`
            The prints the player now wants. Empty clears the card.
        """
        if card_print_ids:
            await self.remove_wishes(player_id, card_print_ids)

        self.session.add_all(
            WishlistEntry(player_id=int(player_id), print_id=print_id)
            for print_id in chosen
        )

    async def remove_wishes(
        self,
        player_id: PlayerID,
        print_ids: Collection[PrintID],
        /,
    ) -> None:
        """
        Delete a player's wishes for the given prints.

        A print the player never wished for is ignored rather than
        reported, so removing a stale selection is not an error.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        print_ids : `Collection[PrintID]`
            The prints to stop wanting. Empty is a no-op.
        """
        if not print_ids:
            return

        await self.session.execute(
            delete(WishlistEntry).where(
                WishlistEntry.player_id == player_id,
                WishlistEntry.print_id.in_(print_ids),
            ),
        )

    async def clear_wishes(self, player_id: PlayerID, /) -> None:
        """
        Delete every wish a player holds.

        Keyed on the player alone rather than on a list of print IDs,
        so a row naming a print the catalog cannot resolve goes too. A
        page lists what it can show; clearing means the table, not the
        page.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        """
        await self.session.execute(
            delete(WishlistEntry).where(
                WishlistEntry.player_id == player_id,
            ),
        )
