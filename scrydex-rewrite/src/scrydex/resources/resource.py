from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from contextlib import aclosing

from pydantic import BaseModel

from scrydex.errors import NotFoundError, QueryError
from scrydex.api import ApiPath
from scrydex.fetch import PageWalk
from scrydex.query import SearchProgress, SearchResults, Source

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Collection
    from typing import Any
    from scrydex.account import Feature
    from scrydex.api import PagesAPI, RecordsAPI
    from scrydex.fetch import Fetcher
    from scrydex.query import SearchQuery
    from scrydex.storage import EntityRepository, ScrydexStorage


__all__ = (
    "Resource",
)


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
        held = await self._repository.get(id, features=features)
        if held is not None:
            return held

        request = self._api.record_request(id, self.INCLUDE)
        if self._fetcher.offline:
            path = ApiPath.parse(request.path)
            raise NotFoundError(path.tcg, path.resource, id)

        stored = await self._fetcher.find(request)
        if stored is not None:
            async with self._storage.transaction():
                ids = await self._repository.store(stored, replayed=True)
            if not ids:
                # It cannot be a row, and buying it again would not help.
                return self._repository.decode_record(stored, stored.data)
            # Under the ID the API gave, which need not be the one asked for.
            held = await self._repository.get(*ids, features=features)
            if held is not None:
                return held
        return await self.buy(id, features=features)

    async def buy(
        self, id: str, *, features: Collection[Feature] = (),
    ) -> EntityT:
        """Return one record from the API, whatever is held."""
        response = await self._fetcher.buy(
            self._api.record_request(id, self.INCLUDE), features,
        )
        async with self._storage.transaction():
            await self._repository.store(
                response, served=self._fetcher.served,
            )
        return self._repository.decode_record(response, response.data)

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
        if local is None:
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
        return await self._storage.coverage.is_complete(
            pages.page_request(1, 1).path,
            await self._repository.count(expansion_id),
            features=features,
        )

    def _walk(
        self,
        pages:    PagesAPI,
        features: Collection[Feature],
        *,
        q:        str | None            = None,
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
            progress = progress,
        )


def check_limit(limit: int | None) -> None:
    """Raise `ValueError` for a limit that asks for nothing."""
    if limit is not None and limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
