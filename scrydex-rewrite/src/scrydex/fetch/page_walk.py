from __future__ import annotations
from typing import TYPE_CHECKING, Any
from contextlib import aclosing
import logging
import sys

from endpoint import paginate_async
from pydantic import BaseModel

from scrydex.errors import APIError

from .page import Page
from .progress import Progress

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Collection
    from datetime import datetime
    from scrydex.account import Feature
    from scrydex.api import ApiRequest, PagesAPI, ScrydexResponse
    from scrydex.storage import EntityRepository, ScrydexStorage
    from .fetcher import Fetcher


__all__ = (
    "PageWalk",
    "PAGE_SIZE",
)


LOG = logging.getLogger(__name__)

PAGE_SIZE = 100
"""Records asked for in one page."""


class PageWalk[EntityT: BaseModel]:
    """One reading of a collection, page by page.

    Every page is stored whole before a record of it is handed out. A walk
    that reads everything records the collection as held.

    Parameters
    ----------
    pages : `PagesAPI`
        The collection, as declared on the API.
    repository : `EntityRepository[EntityT]`
        Where its records are rows.
    q : `str` | `None`
        A Scrydex query. `None` reads the whole collection.
    features : `Collection[Feature]`
        What each record must be up to date in. A stored page with one that
        is not is bought again.
    replay : `bool`
        Whether stored pages may answer.

    Attributes
    ----------
    progress : `Progress`
        What the walk has learned so far.
    """

    def __init__(
        self,
        fetcher:    Fetcher,
        storage:    ScrydexStorage,
        pages:      PagesAPI,
        repository: EntityRepository[EntityT],
        *,
        q:        str | None = None,
        include:  str | None = None,
        features: Collection[Feature] = (),
        replay:   bool = True,
        progress: Progress | None = None,
    ) -> None:
        self._fetcher    = fetcher
        self._storage    = storage
        self._pages      = pages
        self._repository = repository
        self._q          = q
        self._include    = include
        self._features   = features
        self._replay     = replay
        self.progress    = progress or Progress()
        # Of the reading under way, which `_read` starts.
        self._total: int | None       = None
        self._oldest: datetime | None = None
        self._replayed                = False
        self._held: set[str]          = set()

    async def records(
        self, limit: int | None = None,
    ) -> AsyncGenerator[EntityT, None]:
        """Yield each record once.

        Pages are bought whole, so a `limit` saves only the pages after it.

        Raises
        ------
        `ModelValidationError`
            At a record the models reject. Its page is stored.
        """
        given: set[str] = set()
        count   = 0
        changed = True
        while changed:
            changed = False
            async with aclosing(self._read()) as pages:
                async for page in pages:
                    # The stored pages are of a collection that has changed
                    # since, so they may miss a record or repeat one.
                    changed = self._replayed and page.total_count != self._total
                    if changed:
                        LOG.debug("%s changed; buying it again", self._path)
                        self._replay = False
                        break
                    self._note(page)
                    for record in page.records:
                        id = record_id(record)
                        if id in given:
                            continue
                        yield self._decode(page, record, id)
                        if id is not None:
                            given.add(id)
                        count += 1
                        if count == limit:
                            self.progress.complete = count >= page.total_count
                            return

        self.progress.complete = len(self._held) >= (self._total or 0)
        if self._q is None and self.progress.complete:
            await self._record_coverage()

    # GAP-06: a page may be short, so the walk ends on the records counted
    # so far, which `next_page` on an operation is not told.
    async def _read(self) -> AsyncGenerator[Page, None]:
        """Yield every page once from the first."""
        self._total    = None
        self._oldest   = None
        self._replayed = False
        self._held     = set()
        number, seen   = 1, 0

        def next_number(page: Page) -> int | None:
            nonlocal number, seen
            number += 1
            seen   += len(page.records)
            done    = not page.records or seen >= page.total_count
            return None if done else number

        async for page in paginate_async(
            await self._load(1), next_number, self._load, limit=sys.maxsize,
        ):
            yield page

    async def _load(self, number: int) -> Page:
        """Return one page, from storage if its rows still answer."""
        request = self._request(number)
        if self._replay:
            page = await self._find(request)
            if page is not None and self._total in (None, page.total_count):
                return page
        response = await self._fetcher.buy(request, self._features)
        if not is_page(response):
            raise APIError(
                f"GET {response.path} -> 200: the body is not a page", 200,
            )
        return await self._store(response, replayed=False)

    async def _find(self, request: ApiRequest) -> Page | None:
        """Return a stored page, or `None` if it has to be bought."""
        response = await self._fetcher.find(request)
        if response is None or not is_page(response):
            return None
        page = await self._store(response, replayed=True)
        # The rows know what the body cannot: that a price has changed
        # since, or that the row has expired.
        current = await self._repository.rows(
            page.ids, features=self._features,
        )
        return page if len(current) == len(page.ids) else None

    async def _store(
        self, response: ScrydexResponse, *, replayed: bool,
    ) -> Page:
        """Write a page's records, and return it with their rows."""
        async with self._storage.transaction():
            ids = await self._repository.store(
                response,
                served   = () if replayed else self._fetcher.served,
                replayed = replayed,
            )
        return Page(
            response    = response,
            records     = response.data,
            total_count = response.total_count or 0,
            ids         = frozenset(ids),
            rows        = await self._repository.rows(ids),
            replayed    = replayed,
        )

    def _request(self, number: int) -> ApiRequest:
        return self._pages.page_request(
            number, PAGE_SIZE, q=self._q, include=self._include,
        )

    @property
    def _path(self) -> str:
        return self._request(1).path

    def _note(self, page: Page) -> None:
        """Take a page into account."""
        fetched_at = page.response.fetched_at
        if self._total is None:
            self.progress.total_count = page.total_count
            self.progress.as_of       = fetched_at
        self._total    = page.total_count
        self._oldest   = min(self._oldest or fetched_at, fetched_at)
        self._replayed = self._replayed or page.replayed
        self._held.update(page.ids)

    def _decode(self, page: Page, record: Any, id: str | None) -> EntityT:
        row = None if id is None else page.rows.get(id)
        if row is None:
            return self._repository.decode_record(page.response, record)
        return self._repository.decode(row)

    async def _record_coverage(self) -> None:
        """Record that storage now holds the whole collection."""
        assert self._oldest is not None
        async with self._storage.transaction():
            await self._storage.coverage.upsert(
                self._path,
                self._total or 0,
                self._oldest,
                # Asked of the rows now, since an event may have marked some
                # stale after their page arrived.
                features=await self._repository.features_held(self._held),
            )


def is_page(response: ScrydexResponse) -> bool:
    """Return whether an answer is a page, and says how many records exist."""
    return isinstance(response.data, list) and response.total_count is not None


def record_id(record: Any) -> str | None:
    """Return a record's ID, or `None` for one without a usable ID."""
    id = record.get("id") if isinstance(record, dict) else None
    return id if isinstance(id, str) else None
