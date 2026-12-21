from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from lib.enums import PrintFlags
from database.repositories import WishlistRepository
from api.accounts import (
    AccountStatus,
    AccountService,
    status_cache,
)

from .errors import WishlistFullError
from .types import WishlistSnapshot

if TYPE_CHECKING:
    from typing import (
        Collection,
        Sequence,
    )
    from database.models import WishlistEntry
    from database.types import AsyncSession
    from lib.types import (
        PlayerID,
        PrintID,
    )
    from api.content import (
        Catalog,
        Print,
        Card,
    )


__all__ = (
    "WishlistService",
)


LOG = logging.getLogger(__name__)


class WishlistService:
    """
    Read and reconcile one player's wishlist.

    A wish whose print the catalog cannot name is left out of every
    read, but stays in the table and still occupies a slot, since the
    cap is counted in the database.
    """

    def __init__(
        self,
        session:     AsyncSession,
        *,
        catalog:     Catalog,
        max_entries: int,
    ) -> None:
        self._catalog     = catalog
        self._max_entries = max_entries

        self._accounts = AccountService(session, cache=status_cache())
        self._wishes   = WishlistRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────────

    async def load(self, player_id: PlayerID, /) -> WishlistSnapshot:
        """
        Gather one Discord ID's wishlist.

        Returns
        -------
        `WishlistSnapshot`
            The assembled wishlist. An ID with nothing to show carries
            its status and no prints, and `is_available` is False.
        """
        status = await self._accounts.get_status(player_id)

        if status is not AccountStatus.ACTIVE:
            return WishlistSnapshot(
                player_id = int(player_id),
                status    = status,
            )

        rows = await self._wishes.get_wishes(player_id)

        return WishlistSnapshot(
            player_id = int(player_id),
            status    = status,
            prints    = self._resolve(rows),
            capacity  = self.effective_cap(player_id),
        )

    async def count_wishes(self, player_id: PlayerID, /) -> int:
        """Return how many wishes a player holds, resolvable or not."""
        return await self._wishes.count_for(player_id)

    async def wished_prints(
        self,
        player_id: PlayerID,
        card:      Card,
        /,
    ) -> frozenset[PrintID]:
        """Return which of a card's prints a player already wants."""
        rows     = await self._wishes.get_wishes(player_id)
        of_card  = {print_.id for print_ in card.prints}

        return frozenset(
            row.print_id for row in rows if row.print_id in of_card
        )

    # ── Writes ────────────────────────────────────────────────────────────────

    async def set_card_wishes(
        self,
        player_id: PlayerID,
        card:      Card,
        chosen:    Collection[PrintID],
        /,
    ) -> None:
        """
        Reconcile a player's wishes across one card's wishable prints.

        Scored as a whole against the cap, so swapping one print for
        another is not counted as an addition.

        Parameters
        ----------
        chosen : `Collection[PrintID]`
            The prints the player now wants. Anything of the card that
            is not wishable is ignored, and empty clears the card.

        Raises
        ------
        `WishlistFullError`
            If the submit would leave the player over their slot
            count. Nothing is written.
        """
        wishable = {print_.id for print_ in self.wishable_prints(card)}
        keeping  = [print_id for print_id in chosen if print_id in wishable]

        # One read, counted two ways. The list is capped at 25 rows,
        # so filtering in Python is cheaper than a second round trip.
        rows   = await self._wishes.get_wishes(player_id)
        held   = sum(1 for row in rows if row.print_id in wishable)
        wanted = len(rows) - held + len(keeping)

        capacity = self.effective_cap(player_id)
        if wanted > capacity:
            raise WishlistFullError(wanted, capacity)

        await self._wishes.set_card_wishes(player_id, wishable, keeping)

    async def remove_wishes(
        self,
        player_id: PlayerID,
        print_ids: Collection[PrintID],
        /,
    ) -> None:
        """Drop a player's wishes for the given prints."""
        await self._wishes.remove_wishes(player_id, print_ids)

    async def clear_wishes(self, player_id: PlayerID, /) -> None:
        """
        Drop every wish a player holds.

        Clears the table, so rows the catalog cannot name go too.
        """
        await self._wishes.clear_wishes(player_id)

    # ── Eligibility ───────────────────────────────────────────────────────────

    @staticmethod
    def wishable_prints(card: Card, /) -> tuple[Print, ...]:
        """
        Return the prints of a card a player may wish for.

        Drops anything flagged `UNWISHABLE`; empty if every print is.

        Returns
        -------
        `tuple[Print, ...]`
            The eligible prints, in the card's own print order.
        """
        return tuple(
            print_
            for print_ in card.prints
            if not print_.has_flags(PrintFlags.UNWISHABLE)
        )

    # ── Capacity ──────────────────────────────────────────────────────────────

    def effective_cap(self, player_id: PlayerID, /) -> int:
        """
        Return how many prints this player may hold in total.

        The one place the cap is resolved. Flat for everyone today,
        which is why `player_id` goes unused.
        """
        return self._max_entries

    # ── Internals ─────────────────────────────────────────────────────────────

    def _resolve(
        self,
        rows: Sequence[WishlistEntry],
    ) -> tuple[Print, ...]:
        """
        Turn wish rows into prints, dropping what the catalog cannot
        name.

        Returns
        -------
        `tuple[Print, ...]`
            One print per resolvable row, in the given order.
        """
        resolved: list[Print] = []

        for row in rows:
            print_id = row.print_id
            print_   = self._catalog.print(print_id)

            if print_ is None:
                LOG.debug(
                    "Wish on print %s skipped for player %s: not in catalog.",
                    print_id,
                    row.player_id,
                )
                continue

            resolved.append(print_)

        return tuple(resolved)
