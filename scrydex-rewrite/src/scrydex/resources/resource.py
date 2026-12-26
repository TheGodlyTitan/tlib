from __future__ import annotations
from typing import TYPE_CHECKING, Any, ClassVar, Literal
from contextlib import aclosing
from operator import index

from pydantic import BaseModel

from scrydex.errors import NotFoundError, QueryError, StorageError
from scrydex.api import ApiPath
from scrydex.fetch import PageWalk
from scrydex.query import SearchProgress, SearchResults, Source

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Collection, Coroutine
    from datetime import timedelta
    from scrydex.account import Feature
    from scrydex.api import (
        ApiRequest,
        PagesAPI,
        RecordsAPI,
        ScrydexResponse,
    )
    from scrydex.fetch import Fetcher
    from scrydex.query import SearchQuery
    from scrydex.storage import EntityRepository, ScrydexStorage


__all__ = (
    "Resource",
)


type Purchase = tuple[ScrydexResponse, dict[str, bool]]
"""An answer that was bought, and its rows, as `Fetcher.buy` returns them."""


class Resource[EntityT: BaseModel]:
    """One kind of record of one game, read by ID or as a collection.

    Parameters
    ----------
    api : `RecordsAPI`
        Where the records are served.
    repository : `EntityRepository[EntityT]`
        Where they are rows.
    """

    INCLUDE: ClassVar[str | None] = None
    """What every request asks for besides the record. It costs nothing, so
    one stored answer serves every caller."""

    ROUTED: ClassVar[bool] = True
    """Whether a search may choose the database by itself."""

    LOCAL_COMPLETE: ClassVar[bool] = False
    """Whether rows that routing chose can be the whole match."""

    def __init__(
        self,
        api:        RecordsAPI,
        repository: EntityRepository[EntityT],
        storage:    ScrydexStorage,
        fetcher:    Fetcher,
    ) -> None:
        self._api        = api
        self._repository = repository
        self._storage    = storage
        self._fetcher    = fetcher

    async def get(
        self, id: str, *, features: Collection[Feature] = (),
    ) -> EntityT:
        """Return one record, buying it only if no row answers.

        Raises
        ------
        `NotFoundError`
            If the API has no such record, or an offline client holds none.
        """
        request = self._api.record_request(id, self.INCLUDE)

        async def find() -> EntityT | None:
            held = await self._repository.get(id, features=features)
            if held is not None:
                return held
            stored = await self._fetcher.find(request)
            if stored is not None:
                async with self._storage.transaction():
                    ids = await self._repository.store(stored, replayed=True)
                if len(ids) != 1:
                    # It cannot be a row, and buying it again would not help.
                    return self._repository.decode_record(stored, stored.data)
                # Under the ID the API gave, which can differ from the one
                # asked for.
                held = await self._repository.get(*ids, features=features)
                if held is not None:
                    return held
            if self._fetcher.offline:
                path = ApiPath.parse(request.path)
                raise NotFoundError(path.tcg, path.resource, id)
            return None

        found = await self._fetcher.calls.run(
            request.key, find, lambda: self._purchase(request, features),
        )
        if isinstance(found, tuple):
            # Read by the task itself: a sync may be waiting for the same
            # answer, and needs no model to accept it.
            response, _ = found
            return self._repository.decode_record(response, response.data)
        return found

    def _purchase(
        self, request: ApiRequest, features: Collection[Feature],
    ) -> Coroutine[Any, Any, Purchase]:
        return self._fetcher.buy(request, features, self._repository)

    async def get_all(
        self,
        limit: int | None = None,
        *,
        features: Collection[Feature] = (),
    ) -> AsyncGenerator[EntityT, None]:
        """Yield the whole collection, buying the pages not held."""
        check_limit(limit)
        if await self._is_held(self._api, features):
            records = self._repository.select(limit=limit)
        else:
            records = self._walk(self._api, features).records(limit)
        async with aclosing(records):
            async for record in records:
                yield record

    # ── Syncs ────────────────────────────────────────────────────────────────

    async def sync_record(
        self,
        id:       str,
        max_age:  timedelta | None,
        features: Collection[Feature] = (),
    ) -> int:
        """Buy one record again, and return how many rows were written.

        That is none if the row is younger than `max_age`.

        Raises
        ------
        `ModelValidationError`
            If the record cannot be kept as a row. Its body is stored.
        """
        request = self._api.record_request(id, self.INCLUDE)

        bought  = False

        async def buy() -> Purchase:
            nonlocal bought
            bought = True
            return await self._purchase(request, features)

        async def spared() -> Literal[True] | None:
            assert max_age is not None
            age = max_age.total_seconds()
            return await self._repository.is_fresh(id, age) or None

        if max_age is None:
            answer, rows = await self._fetcher.calls.offer(request.key, buy)
        else:
            found = await self._fetcher.calls.run(
                request.key, spared, buy, take=True,
            )
            if found is True:
                return 0
            answer, rows = found
        if not rows:
            # Says what is wrong with it, if the models know.
            self._repository.decode_record(answer, answer.data)
            raise StorageError(f"{request.path} cannot be kept as a row")
        return len(rows) if bought else 0

    async def sync_pages(
        self,
        pages:    PagesAPI,
        max_age:  timedelta | None,
        features: Collection[Feature] = (),
    ) -> int:
        """Buy a collection again, and return how many rows were written.

        That is none if every page was read within `max_age`.
        """
        walk = self._walk(pages, features, replay=False)
        if max_age is None:
            return await walk.store()
        path    = pages.page_request(1, 1).path
        age     = max_age.total_seconds()
        written = 0

        async def buy() -> int:
            nonlocal written
            written = await walk.store()
            return written

        async def spared() -> int | None:
            read = await self._storage.coverage.was_read(path, age)
            return 0 if read else None

        # A page's key has a query, so this one cannot be mistaken for it.
        await self._fetcher.calls.run(path, spared, buy, take=True)
        return written

    # ── Searches ─────────────────────────────────────────────────────────────

    def search(
        self,
        query: SearchQuery[EntityT],
        *,
        local: bool | None = None,
        limit: int | None = None,
    ) -> SearchResults[EntityT]:
        """Return the records matching a query, from the API or storage.

        Records bought are stored. No coverage row is written, because the
        matches are not the collection.

        Parameters
        ----------
        local
            `True` is the database, `False` the API, and `None` lets the SDK
            choose. An offline client has only the database.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `QueryError`
            If `local` is `False` and the query has a filter the API has no
            form for.
        """
        check_limit(limit)
        offline = self._fetcher.offline
        if query.local_only():
            if local is False and not offline:
                raise QueryError(
                    "this query carries a filter the API has no form for "
                    "-- any_of, none_of or has_all -- so local=False "
                    "leaves it no source; search local=True, or "
                    "local=None and let it answer from the database",
                )
            local = True
        elif offline:
            local = True

        progress = SearchProgress()
        if local is None and self.ROUTED:
            walk, source = self._routed(query, progress, limit), None
        elif local:
            walk   = self._search_stored(query, progress, limit)
            source = Source.LOCAL
        else:
            walk   = self._search_api(query, progress, limit)
            source = Source.API
        return SearchResults(walk, source=source, progress=progress)

    async def _routed(
        self,
        query:    SearchQuery[EntityT],
        progress: SearchProgress,
        limit:    int | None,
    ) -> AsyncGenerator[EntityT, None]:
        """Yield the matches from whichever source can answer.

        Choosing reads the database, which `search` cannot await.
        """
        local = await self._prefer_local(query)
        if local:
            progress.source = Source.LOCAL
            walk            = self._search_stored(query, progress, limit)
        else:
            progress.source = Source.API
            walk            = self._search_api(query, progress, limit)

        async with aclosing(walk):
            async for record in walk:
                yield record

        # Reached only by a walk read to its end.
        if local and self.LOCAL_COMPLETE:
            progress.complete = limit is None

    async def _prefer_local(self, query: SearchQuery[EntityT]) -> bool:
        """Override to say when the database answers as the API would."""
        return False

    def _search_api(
        self,
        query:    SearchQuery[EntityT],
        progress: SearchProgress,
        limit:    int | None,
    ) -> AsyncGenerator[EntityT, None]:
        q = query.to_q()
        return self._walk(self._api, (), q=q, progress=progress).records(limit)

    def _search_stored(
        self,
        query:    SearchQuery[EntityT],
        progress: SearchProgress,
        limit:    int | None,
    ) -> AsyncGenerator[EntityT, None]:
        where, binds = query.to_sql("entity.data")
        return self._matches(where, binds, progress, limit)

    async def _matches(
        self,
        where:    str,
        binds:    list[Any],
        progress: SearchProgress,
        limit:    int | None,
    ) -> AsyncGenerator[EntityT, None]:
        """Yield the matching rows, noting how current they are."""
        rows = self._repository.select(where, binds, limit=limit)
        async with aclosing(rows):
            async for row in rows:
                fetched_at = getattr(row, "fetched_at", None)
                if fetched_at is not None and (
                    progress.as_of is None or fetched_at > progress.as_of
                ):
                    progress.as_of = fetched_at
                yield row

    async def _get_in_expansion(
        self,
        pages:        PagesAPI,
        expansion_id: str,
        limit:        int | None,
        features:     Collection[Feature] = (),
    ) -> list[EntityT]:
        """Return one expansion's records, buying the pages not held."""
        check_limit(limit)
        if await self._is_held(pages, features, expansion_id):
            return (await self._repository.in_expansion(expansion_id))[:limit]
        walk = self._walk(pages, features).records(limit)
        async with aclosing(walk):
            return [record async for record in walk]

    async def _is_held(
        self,
        pages:        PagesAPI,
        features:     Collection[Feature],
        expansion_id: str | None = None,
    ) -> bool:
        """Return whether the rows are the whole collection.

        Parameters
        ----------
        features
            What every row must be up to date in. Offline it is not asked,
            since nothing better can be had.
        """
        rows = self._repository
        held = await rows.count(expansion_id)
        if features and not self._fetcher.offline:
            # The collection may have had what a card bought since lacks.
            if await rows.count(expansion_id, features=features) < held:
                return False
        return await self._storage.coverage.is_complete(
            pages.page_request(1, 1).path,
            held,
            features = features,
            # Fresh rows of other cards could make up the number otherwise.
            max_age  = rows.ttl,
        )

    def _walk(
        self,
        pages:    PagesAPI,
        features: Collection[Feature],
        *,
        q:        str | None            = None,
        replay:   bool                  = True,
        progress: SearchProgress | None = None,
    ) -> PageWalk[EntityT]:
        return PageWalk(
            self._fetcher,
            self._storage,
            pages,
            self._repository,
            q        = q,
            include  = self.INCLUDE,
            features = features,
            replay   = replay,
            progress = progress,
        )


def check_limit(limit: int | None) -> None:
    """Raise `ValueError` for a limit that asks for nothing.

    One that is no whole number would never be reached, so it raises
    `TypeError`.
    """
    if limit is not None and index(limit) < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
