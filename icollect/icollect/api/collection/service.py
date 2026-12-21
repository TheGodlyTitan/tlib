from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from database.repositories import CopyRepository
from api.accounts import (
    AccountStatus,
    AccountService,
    status_cache,
)

from .holdings import CollectionHoldings

if TYPE_CHECKING:
    from database.types import AsyncSession
    from lib.types import PlayerID
    from api.content import Catalog


__all__ = (
    "CollectionService",
)


LOG = logging.getLogger(__name__)


class CollectionService:
    """
    Reads one player's collection and returns it as a single value.

    Read-only. The session `iCollectAPI.get_service` opens commits an
    empty transaction on exit.

    One query for the whole collection
    ----------------------------------
    `load` calls `CopyRepository.get_by_player` once and passes the rows
    to `CollectionHoldings.build`, which resolves every level (per-print
    counts, card, expansion and series tallies, per-copy facts) through
    the catalog. No other query runs, at any depth.

    No relations are eager-loaded: the card and print come from
    `Catalog`, so a join would fetch rows the catalog already holds.

    Status is checked first
    -----------------------
    `load` resolves the account status before reading the copy table and
    returns empty holdings for anything other than ACTIVE, matching
    `ProfileService` and `WishlistService`. Unregistered Discord IDs,
    deleted accounts and banned accounts all get the same empty answer.

    The check goes through `AccountService` on the same session and
    shares the extension's process-wide `StatusCache`, so it reuses the
    result the invoking command's own check just produced.
    """
    def __init__(
        self,
        session: AsyncSession,
        *,
        catalog: Catalog,
    ) -> None:
        self._catalog = catalog

        self._accounts = AccountService(session, cache=status_cache())
        self._copies   = CopyRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────────

    async def load(self, player_id: PlayerID, /) -> CollectionHoldings:
        """
        Gather one Discord ID's collection.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read.

        Returns
        -------
        `CollectionHoldings`
            The assembled collection. Always a value, never None: an ID
            with nothing to show gets empty holdings, and `is_empty` is
            True for it. A caller cannot tell an unregistered ID from a
            registered one holding no cards, which is deliberate.
        """
        status = await self._accounts.get_status(player_id)

        if status is not AccountStatus.ACTIVE:
            return CollectionHoldings.build((), self._catalog)

        copies = await self._copies.get_by_player(player_id)

        return CollectionHoldings.build(copies, self._catalog)
