"""The listings resource, the only one in the SDK built on snapshots.

Every other resource stores one row per entity, because a card and an
expansion are things the publisher releases: bounded, countable, and
still the same card tomorrow. Listings come from sellers, there is no
total that makes the stored ones the whole of them, and a listing's
value is what it says about right now.

So a listing is never stored on its own. What is stored is a snapshot,
the top N listings of one card under one sort order, bought in one go
and replaced whole, which is the only shape that can carry an honest
timestamp: no table of loose listings records which hundred were the
newest together.

That is also what bounds the spend. There is no sweep of every listing
the API holds, and the two calls that buy anything name a card.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from .enums import ListingSort
from .repository import PokemonRepository
from scrydex.core import BaseResource, PAGE_SIZE

if TYPE_CHECKING:
    from datetime import timedelta
    from typing import Any
    from .models import ListingSnapshot
    from .namespace import PokemonNamespace


__all__ = (
    "PokemonListingsResource",
)


LOG = logging.getLogger(__name__)


class PokemonListingsResource(BaseResource):
    """``GET /pokemon/v1/cards/{id}/listings``, stored as snapshots.

    Three calls: `get` reads a stored snapshot and costs nothing,
    `discover` buys one, and `refresh` buys stored ones again under a
    cap.
    """

    _namespace: PokemonNamespace
    _repository: PokemonRepository

    PATH   = "listings"
    ENTITY = "listing"

    def __init__(self, namespace: PokemonNamespace) -> None:
        super().__init__(namespace)
        # No TTL and no prefix: a snapshot carries its own age in
        # `updated_at`, and there is only ever the one table.
        connection       = self._storage.connection
        self._repository = PokemonRepository(connection)

    def _card_url(self, card_id: str) -> str:
        """Return the collection's path.

        It lives under ``cards/`` but answers with listings, so this
        resource owns it rather than the cards resource.
        """
        return self._namespace._url("cards", card_id, self.PATH)

    # A snapshot is not one of `BaseResource`'s records, so this `get`
    # answers a card and a sort order rather than an ID.
    async def get(  # type: ignore[override]
        self, card_id: str, sort: ListingSort = ListingSort.NEWEST,
    ) -> ListingSnapshot | None:
        """Return the stored snapshot of the card under that sort order.

        Never reaches the API, and so never costs a credit; `discover`
        is the call that spends. A snapshot carries its own
        `updated_at`, and reading that is how a caller decides whether
        to pay for a fresher one.

        Parameters
        ----------
        card_id : `str`
            The card whose snapshot to read.
        sort : `ListingSort`
            Which sort order's snapshot to read.

        Returns
        -------
        `ListingSnapshot` | `None`
            The snapshot, or `None` where none was ever taken.
        """
        return await self._repository.get_snapshot(card_id, sort)

    async def discover(
        self,
        *,
        card_id: str,
        sort:    ListingSort = ListingSort.NEWEST,
        n:       int = 100,
    ) -> None:
        """Buy the card's top `n` listings and write them as a snapshot.

        Replaces whatever snapshot stood at that card and sort order.
        Nothing already stored answers for a page: a snapshot of what
        was true an hour ago is not an answer to what is true now.

        Parameters
        ----------
        card_id : `str`
            The card whose listings to buy, such as `"base1-4"`.
        sort : `ListingSort`
            The order to ask the API for, which is also half the
            snapshot's key.
        n : `int`
            How many listings the snapshot holds. Pages are bought
            whole, so an `n` of 150 buys two pages and stores 150. A
            card with fewer listings than `n` stores what it has.

        Raises
        ------
        `ValueError`
            If `n` is below 1.
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
            This call returns no object, so one with nowhere to write
            would be nothing but a spent credit.
        `LocalOnlyError`
            If the client has no API session.
        `NotFoundError`
            If the API has no card with that ID.
        """
        self._require_storage("discover_listings")

        if n < 1:
            raise ValueError(f"n must be at least 1, got {n}")

        await self._replace(card_id, sort, {
            "orderBy":   sort.order_by,
            "page_size": min(n, PAGE_SIZE),
            "n":         n,
        })

    async def refresh(
        self,
        *,
        card_id:       str | None = None,
        max_age:       timedelta | None = None,
        max_snapshots: int = 25,
    ) -> int:
        """Buy stored snapshots again, stalest first, and return how
        many were replaced.

        Each one is replayed with the query it was discovered under,
        sort and size included, read back off the row, so a refresh
        cannot shrink a snapshot or reorder it. Nothing new is
        discovered: a card with no snapshot is not a card this call buys
        anything for.

        Parameters
        ----------
        card_id : `str` | `None`
            Narrow to one card's snapshots. `None`, the default,
            considers every snapshot stored.
        max_age : `timedelta` | `None`
            Only replace snapshots older than this. `None`, the default,
            replaces them whatever their age.
        max_snapshots : `int`
            How many snapshots one call may buy. It caps the snapshots
            and not their size, so the worst case is `max_snapshots`
            snapshots of their own stored size each.

        Returns
        -------
        `int`
            How many snapshots were replaced. `0` where nothing stored
            was stale enough, which is also what it cost. A result equal
            to `max_snapshots` left stale snapshots behind.

        Raises
        ------
        `ValueError`
            If `max_snapshots` is below 1.
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
        `LocalOnlyError`
            If the client has no API session.
        """
        self._require_storage("refresh_listings")

        if max_snapshots < 1:
            raise ValueError(
                f"max_snapshots must be at least 1, got {max_snapshots}",
            )

        # Capped in SQL rather than counted here, so the spend is
        # bounded before the first request is sent.
        stale = await self._repository.stale_snapshots(
            card_id = card_id,
            max_age = None if max_age is None else max_age.total_seconds(),
            limit   = max_snapshots,
        )

        for snapshot in stale:
            await self._replace(
                snapshot.card_id, snapshot.sort, snapshot.params,
            )

        LOG.debug("refreshed %d listing snapshot(s)", len(stale))
        return len(stale)

    async def _replace(
        self, card_id: str, sort: ListingSort, params: dict[str, Any],
    ) -> None:
        """Buy the listings `params` describes and write them over the
        snapshot at that card and sort order.

        Every page is requested with ``stored_ok=False``: a stored body
        is a record of a past moment, and a snapshot has to be current.
        The row is written once, at the end, from pages that were all
        bought in this call.

        Parameters
        ----------
        card_id : `str`
            The card the snapshot belongs to.
        sort : `ListingSort`
            The sort order the snapshot is keyed by.
        params : `dict[str, Any]`
            The query to send, including the page size, and the query
            the row records for a later refresh.
        n : `int`
            How many listings to keep.
        """
        wanted = params["n"]
        records: list[dict[str, Any]] = []
        page = 1

        while True:
            response = await self._namespace._request(  # naming: ignore[VIS013]
                self._card_url(card_id),
                {
                    "page":      page,
                    "page_size": params["page_size"],
                    "orderBy":   params["orderBy"],
                },
                stored_ok=False,
            )
            batch = [response.stamp(r) for r in response.data]
            records.extend(batch)

            # `total_count` is the API's own count of the collection, so
            # a short page does not end the walk; holding all of it, or
            # all that was asked for, does.
            if not batch or len(records) >= response.total_count:
                break
            if len(records) >= wanted:
                break
            page += 1

        # Pages are bought whole, so the last one can overshoot. The
        # snapshot holds what it says it holds.
        records = records[:wanted]

        LOG.debug(
            "snapshot %s/%s: %d listing(s) over %d page(s)",
            card_id, sort.value, len(records), page,
        )

        async with self._storage.transaction():
            await self._repository.upsert_snapshot(
                card_id, sort, params, records, response.fetched_at,
            )
