from __future__ import annotations
from typing import TYPE_CHECKING
from operator import index
import logging
import sys

from endpoint import paginate_async

from scrydex.errors import (
    APIError,
    AuthenticationError,
    AuthorizationError,
    ConnectionFailedError,
    NotFoundError,
    RateLimitError,
)
from scrydex.fetch import PAGE_SIZE, is_page

from .enums import ListingSort
from .listing_repository import ListingRepository
from .listings_read import ListingsRead

if TYPE_CHECKING:
    from datetime import timedelta
    from scrydex.api import CardsAPI, ScrydexResponse
    from scrydex.clients import Runtime
    from .models import ListingSnapshot


__all__ = (
    "ListingsResource",
)


LOG = logging.getLogger(__name__)

NOT_OF_THE_CARD = (
    AuthenticationError,
    AuthorizationError,
    ConnectionFailedError,
    RateLimitError,
)
"""Failures that every card would meet, so that say nothing about one."""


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
        self._runtime.require_storage("discover_listings")
        if index(n) < 1:
            raise ValueError(f"n must be at least 1, got {n}")
        await self._replace(card_id, ListingSort(sort), n)

    async def refresh(
        self,
        card_id:       str | None,
        max_age:       timedelta | None,
        max_snapshots: int,
    ) -> int:
        """Buy stored snapshots again, oldest first, and return how many."""
        self._runtime.require_storage("refresh_listings")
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
        for snapshot in oldest:
            try:
                replaced += await self._refresh_one(*snapshot)
            except NotFoundError:
                # The other snapshots are still there to replace.
                LOG.warning(
                    "card %s has gone; its listings are kept", snapshot[0],
                )
        return replaced

    async def _refresh_one(
        self, card_id: str, sort: ListingSort, n: int, tried_at: str,
    ) -> bool:
        """Buy one snapshot again, unless it changed since `tried_at`.

        Returns
        -------
        `bool`
            Whether it was replaced.
        """
        async def changed() -> bool | None:
            now = await self._repository.tried_at(card_id, sort)
            return None if now == tried_at else False

        async def buy() -> bool:
            try:
                return await self._replace(card_id, sort, n, tried_at)
            except APIError as exc:
                if not isinstance(exc, NOT_OF_THE_CARD):
                    async with self._runtime.storage.transaction():
                        await self._repository.note_try(card_id, sort)
                raise

        return await self._runtime.fetcher.calls.run(
            f"listings {card_id} {sort}", changed, buy,
        )

    async def _replace(
        self,
        card_id:  str,
        sort:     ListingSort,
        n:        int,
        tried_at: str | None = None,
    ) -> bool:
        """Buy a snapshot's pages, then write it whole.

        Parameters
        ----------
        tried_at
            Write only over the snapshot last tried then. Another may have
            been bought meanwhile, or all of them cleared.

        Returns
        -------
        `bool`
            Whether it was written.
        """
        pages   = self._cards.listings.bind(card_id=card_id)
        size    = min(n, PAGE_SIZE)
        so_far  = ListingsRead(n)
        number  = 1
        written = False

        async def keep(page: ScrydexResponse) -> None:
            """Write the snapshot, if this page is the last."""
            nonlocal written
            read = so_far.add(page) if is_page(page) else so_far
            if not read.complete:
                return
            written = tried_at is None or tried_at == (
                await self._repository.tried_at(card_id, sort)
            )
            if written:
                await self._repository.upsert(
                    card_id,
                    sort,
                    {"orderBy": sort.order_by, "page_size": size, "n": n},
                    read.listings,
                    page.fetched_at,
                )

        async def load(number: int) -> ScrydexResponse:
            # Never from a stored body, which says nothing about now.
            page, _ = await self._runtime.fetcher.buy(
                pages.page_request(number, size, order_by=sort.order_by),
                # With the last page, so that a cancellation loses neither.
                keep=keep,
            )
            if not is_page(page):
                raise APIError(
                    f"GET {page.path} -> 200: the body is not a page", 200,
                )
            unusable = sum(not isinstance(each, dict) for each in page.data)
            if unusable:
                LOG.warning(
                    "%d record(s) of %s are no listings", unusable, page.path,
                )
            return page

        # GAP-06, as in `PageWalk`.
        def next_number(page: ScrydexResponse) -> int | None:
            nonlocal number, so_far
            number += 1
            so_far  = so_far.add(page)
            return None if so_far.complete else number

        async for _ in paginate_async(
            await load(1), next_number, load, limit=sys.maxsize,
        ):
            pass
        return written
