from __future__ import annotations
from typing import TYPE_CHECKING, Any
import logging
import sys

from endpoint import paginate_async

from scrydex.errors import APIError, NotFoundError, StorageRequiredError
from scrydex.fetch import PAGE_SIZE
from scrydex.fetch.page_walk import is_page

from .enums import ListingSort
from .listing_repository import ListingRepository

if TYPE_CHECKING:
    from datetime import timedelta
    from scrydex.api import CardsAPI, ScrydexResponse
    from scrydex.clients import Runtime
    from .models import ListingSnapshot


__all__ = (
    "ListingsResource",
)


LOG = logging.getLogger(__name__)


class ListingsResource:
    """The listings of cards, kept as snapshots.

    Sellers add and remove listings all the time, so a loose one says
    nothing. A snapshot is the first listings of one card in one order,
    bought together and replaced together.
    """

    def __init__(self, cards: CardsAPI, runtime: Runtime) -> None:
        self._cards      = cards
        self._runtime    = runtime
        self._repository = ListingRepository(runtime.storage.connection)

    async def get(
        self, card_id: str, sort: ListingSort,
    ) -> ListingSnapshot | None:
        """Return the stored snapshot, or `None` if there is none."""
        return await self._repository.get(card_id, ListingSort(sort))

    async def discover(self, card_id: str, sort: ListingSort, n: int) -> None:
        """Buy a card's first `n` listings and store them as a snapshot."""
        self._require_storage("discover_listings")
        if n < 1:
            raise ValueError(f"n must be at least 1, got {n}")
        await self._replace(card_id, ListingSort(sort), n)

    async def refresh(
        self,
        card_id:       str | None,
        max_age:       timedelta | None,
        max_snapshots: int,
    ) -> int:
        """Buy stored snapshots again, oldest first, and return how many."""
        self._require_storage("refresh_listings")
        if max_snapshots < 1:
            raise ValueError(
                f"max_snapshots must be at least 1, got {max_snapshots}",
            )
        oldest = await self._repository.oldest(
            card_id,
            None if max_age is None else max_age.total_seconds(),
            max_snapshots,
        )
        replaced = 0
        for id, sort, n in oldest:
            try:
                await self._replace(id, sort, n)
            except NotFoundError:
                # It stays the oldest, so raising would stop every refresh.
                LOG.warning("card %s has gone; its listings are kept", id)
            else:
                replaced += 1
        return replaced

    async def _replace(self, card_id: str, sort: ListingSort, n: int) -> None:
        """Buy a snapshot's pages, then write it whole."""
        pages  = self._cards.listings.bind(card_id=card_id)
        size   = min(n, PAGE_SIZE)
        number = 1
        listings: list[dict[str, Any]] = []

        async def load(number: int) -> ScrydexResponse:
            # Never from a stored body, which says nothing about now.
            response = await self._runtime.fetcher.buy(
                pages.page_request(number, size, order_by=sort.order_by),
            )
            if not is_page(response):
                raise APIError(
                    f"GET {response.path} -> 200: the body is not a page", 200,
                )
            listings.extend(map(response.stamp, response.data))
            return response

        # GAP-06, as in `PageWalk`.
        def next_number(page: ScrydexResponse) -> int | None:
            nonlocal number
            number += 1
            enough  = min(n, page.total_count or 0)
            done    = not page.data or len(listings) >= enough
            return None if done else number

        async for page in paginate_async(
            await load(1), next_number, load, limit=sys.maxsize,
        ):
            fetched_at = page.fetched_at

        storage = self._runtime.storage
        async with storage.transaction():
            await self._repository.upsert(
                card_id,
                sort,
                {"orderBy": sort.order_by, "page_size": size, "n": n},
                listings[:n],
                fetched_at,
            )

    def _require_storage(self, asked: str) -> None:
        if not self._runtime.config.storage.enabled:
            raise StorageRequiredError(asked)
