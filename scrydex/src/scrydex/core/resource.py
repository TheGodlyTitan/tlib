"""Holds the resource base every endpoint family is built from.

A resource owns the paths, the models, the repository and the storage
reads for one endpoint family, and takes the transport, storage and plan
from the namespace it is bound to.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from contextlib import aclosing
import logging
import math

from scrydex.errors import QueryError, StorageRequiredError
from scrydex.query import SearchResults, Source
from scrydex.utils import validate_model

if TYPE_CHECKING:
    from collections.abc import (
        MutableMapping,
        AsyncGenerator,
        AsyncIterator,
        Collection,
        Awaitable,
        Sequence,
        Callable,
    )
    from typing import Any
    from datetime import timedelta
    from pydantic import BaseModel
    from scrydex.account import Feature
    from scrydex.lib import Language, LanguageCode
    from scrydex.query import SearchQuery
    from .client import NamespaceHost
    from .namespace import Namespace


__all__ = (
    "BaseResource",
    "ExpansionScopedResource",
    "stamped",
    "each",
    "PAGE_SIZE",
)


LOG = logging.getLogger(__name__)

PAGE_SIZE = 100
"""The number of records `BaseResource._sweep` requests per page, the maximum
the API serves."""


class BaseResource[ModelT: BaseModel]:
    """One endpoint family of a namespace, bound to the one that owns it.

    Holds the paths, the models, the retrieval contract, the page walk
    and the coverage bookkeeping for one family of endpoints, such as
    cards or expansions, and reads everything else off its namespace.

    What one family does differently is declared rather than rewritten:
    the class attributes below, the repository bindings, and the four
    hooks -- `INCLUDE`, `_wanted`, `_served` and `_prefer_local`.
    """

    PATH: ClassVar[str]
    """The path segment this family lives under, below the namespace's."""

    ENTITY: ClassVar[str]
    """What one record of the family is called, in messages and in the
    name `sync` quotes when it needs a database."""

    NESTED: ClassVar[tuple[str, ...]] = ()
    """Keys of a payload holding a record of their own, stamped with the
    payload's moment. Defaults to no keys."""

    INCLUDE: ClassVar[str | None] = None
    """The ``include`` every request of this family carries. `None`, the
    default, asks for none and sends no parameter."""

    COLUMN: ClassVar[str] = "data"
    """The column a stored search compiles its query against."""

    ROUTES_LOCAL: ClassVar[bool] = False
    """Whether a ``local=None`` search may take the database, which is
    `_prefer_local`'s question. `False`, the default, leaves the API to
    answer and says so before the walk starts."""

    LOCAL_COMPLETE: ClassVar[bool] = False
    """Whether a local search walk read to its end covered the whole
    match, and may report `complete`."""

    model: type[ModelT]
    """The namespace's model for this family, which every payload here
    validates into.

    Passed to the constructor, because a type parameter is not there at
    runtime for the resource to read its model off. Left unset by a
    family whose records are not one model, such as Pokemon's listings.
    """

    _namespace: Namespace[Any, Any, Any]
    _client: NamespaceHost
    _repository: Any
    """The rows of this family, built by the subclass from the host
    beneath its namespace. Typed `Any` because each family's repository
    is a different class, which the subclass narrows."""

    _prefix: str
    """What this game's tables are named with, composed from
    `TCG.package` and never a caller's string: a repository interpolates
    it into its SQL, SQLite taking no parameter in place of a table
    name."""

    _ttl: float
    """How many seconds a stored row stays valid, as a repository filters
    on it: `StorageConfig.entity_ttl` in seconds, or infinity for the
    `None` the configuration says forever with."""

    def __init__(
        self,
        namespace: Namespace[Any, Any, Any],
        model:     type[ModelT] | None = None,
    ) -> None:
        if model is not None:
            self.model = model
        self._namespace = namespace
        self._client    = namespace._client
        self._storage   = namespace._client._storage
        self._prefix    = f"scrydex_{namespace.GAME.package}"
        entity_ttl      = self._client.config.storage.entity_ttl
        self._ttl = (
            math.inf if entity_ttl is None else entity_ttl.total_seconds()
        )

    def _url(self, *parts: str, language: str | None = None) -> str:
        return self._namespace._url(self.PATH, *parts, language=language)

    def _params(self) -> dict[str, Any] | None:
        """Return the query parameters every request of this family carries.

        Returns
        -------
        `dict[str, Any]` | `None`
            The family's `INCLUDE`, or `None` when it asks for none, so
            that a request without one is keyed the way it always was.
        """
        return {"include": self.INCLUDE} if self.INCLUDE else None

    def _collection_url(
        self, expansion_id: str | None, language: str | None,
    ) -> str:
        """Return the path of the collection a sync covers.

        Override where the API serves a family's collection under an
        expansion.

        Parameters
        ----------
        expansion_id : `str` | `None`
            The expansion to confine the collection to. `None` is the
            namespace's whole collection.
        language : `str` | `None`
            A language path segment to insert, as `_url` takes it.

        Returns
        -------
        `str`
            The collection's path, which is also its coverage scope.

        Raises
        ------
        `ValueError`
            If `expansion_id` is given for a family the API does not
            serve per expansion. `ExpansionScopedResource` is the one
            that does.
        """
        if expansion_id is not None:
            raise ValueError(
                f"the API serves no {self.ENTITY}s of one expansion: "
                f"expansion_id={expansion_id!r}",
            )
        return self._url(language=language)

    # Repository bindings. One family's rows are read and written through
    # differently named repository calls; these are where the names live.

    async def _stored(self, entity_id: str, **features: bool) -> ModelT | None:
        """Return one record from the database, or `None` for no row.

        Override to read the row through the family's own repository
        call.

        Parameters
        ----------
        entity_id : `str`
            The record's unique identifier.
        **features : `bool`
            What the row must carry, for a family whose rows can lack
            something. A row that lacks one is not a row.
        """
        raise NotImplementedError

    async def _write(self, record: dict[str, Any]) -> None:
        """Write one payload to the database, inside the caller's
        transaction.

        Override to write it through the family's own repository call.
        """
        raise NotImplementedError

    async def _stored_all(self) -> tuple[int, AsyncGenerator[ModelT, None]]:
        """Return how many records the database holds, and all of them.

        Override to count and walk the rows through the family's own
        repository calls.

        Returns
        -------
        `tuple[int, AsyncGenerator[ModelT, None]]`
            The live count the coverage row is judged against, and a
            walk of the rows that is read only if it passes.
        """
        raise NotImplementedError

    def _stored_matches(
        self, where: str, binds: Sequence[Any],
    ) -> AsyncGenerator[ModelT, None]:
        """Return the rows a compiled ``WHERE`` fragment matches.

        Override to search through the family's own repository call.
        """
        raise NotImplementedError

    async def _stored_is_fresh(self, entity_id: str, max_age: float) -> bool:
        """Return whether one record is stored and younger than `max_age`
        seconds.

        Override to ask the family's own repository.
        """
        raise NotImplementedError

    # Hooks. Everything above and below is one family's own; these four
    # are what the families differ by.

    def _wanted(self, **features: bool) -> tuple[Feature, ...]:
        """Return the features the caller asked a record to come back with.

        Override to name the family's own feature keywords.

        Drives both the plan check every request is preceded by and the
        features a coverage row is judged against, so a family that
        names none is a family whose requests check no plan:
        `Scrydex.require` asking for nothing sends nothing.

        Parameters
        ----------
        **features : `bool`
            The family's own feature keywords, as its callers pass them.

        Returns
        -------
        `tuple[Feature, ...]`
            No features, for a family whose records always carry
            everything there is.
        """
        return ()

    def _served(self, wanted: tuple[Feature, ...]) -> Collection[Feature]:
        """Return the features a finished sweep may claim its records carry.

        Override where a sweep carries features other than the ones
        asked for.

        Parameters
        ----------
        wanted : `tuple[Feature, ...]`
            What the caller asked for, from `_wanted`.

        Returns
        -------
        `Collection[Feature]`
            `wanted` itself, which for a family that names no features
            records none.
        """
        return wanted

    async def _prefer_local(self, query: SearchQuery[ModelT]) -> bool:
        """Return whether the database answers this ``local=None`` search.

        Override to let a family's own database read answer.

        Consulted only by a family whose `ROUTES_LOCAL` is `True`; the
        others have no database read to make and let the API answer.

        Parameters
        ----------
        query : `SearchQuery[ModelT]`
            The query to judge.

        Returns
        -------
        `bool`
            `False`, which routes to the API.
        """
        return False

    # One record

    async def get(self, entity_id: str, **features: Any) -> ModelT:
        """Return the record with the given ID, preferring storage.

        Reads the row first and calls `fetch` only when the repository
        holds none satisfying `features`.
        """
        record = await self._stored(entity_id, **features)
        # The repository answers `None` for a row it does not hold.
        # This is where that becomes a decision: pay the API.
        if record is not None:
            LOG.debug("served %s %s from storage", self.ENTITY, entity_id)
            return record
        return await self.fetch(entity_id, stored_ok=True, **features)

    async def fetch(
        self,
        entity_id: str,
        *,
        stored_ok: bool = False,
        **features: Any,
    ) -> ModelT:
        """Request the record from the API, store it, and validate it.

        The plan is checked before the request is sent. The response
        body is committed to storage before validation, and the
        record's own row is written after it. `stored_ok` lets a stored
        response body answer instead of a new request.
        """
        await self._client.require(*self._wanted(**features))

        response = await self._namespace._request(  # naming: ignore[VIS013]
            self._url(entity_id), self._params(), stored_ok=stored_ok,
        )
        record = response.stamp(response.data, *self.NESTED)
        entity = validate_model(self.model, record)

        async with self._storage.transaction():
            await self._write(record)

        return entity

    # Collections

    async def _sweep(
        self,
        scope: str,
        *,
        query:     str | None = None,
        limit:     int | None = None,
        stored_ok: bool = False,
        meta:      MutableMapping[str, Any] | None = None,
        **features: Any,
    ) -> AsyncIterator[ModelT]:
        """Walk a collection's pages, yielding one record at a time.

        `sweep` is the walk, and documents `query`, `limit`, `stored_ok`
        and `meta`. What this adds is the plan check and the parameters
        every page of this family carries.

        Parameters
        ----------
        scope : `str`
            The collection's path, which is also its coverage scope.
        **features : `bool`
            What each record must carry. Checked against the account's
            plan before the first request.

        Yields
        ------
        `ModelT`
            Each record in the collection, in the order the API paged it.

        Raises
        ------
        `PlanAccessError`
            If the account's plan does not reach something asked for.
        """
        wanted = self._wanted(**features)
        await self._client.require(*wanted)

        async for record in self.sweep(
            scope,
            self.model,
            self._write,
            nested    = self.NESTED,
            params    = self._params(),
            query     = query,
            limit     = limit,
            stored_ok = stored_ok,
            meta      = meta,
            # A callable, not a value: `_served` may read the plan, and
            # the plan is read by the first request this walk sends.
            served    = lambda: self._served(wanted),
        ):
            yield record

    async def get_all(
        self, *, limit: int | None = None, **features: Any,
    ) -> AsyncIterator[ModelT]:
        """Yield every record of the namespace, preferring storage.

        Answers from storage when a coverage row vouches for the whole
        collection against a live count of the rows, and hands off to
        `fetch_all` otherwise. A partly held collection is walked in
        full: paging is offset-based over the whole collection, so the
        records already stored sit inside pages that are requested
        anyway.
        """
        if limit is not None and limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")

        scope = self._url()
        # Counted without regard to what a row carries: the coverage row
        # is what says whether the sweep was served prices, because a
        # card nobody has graded carries none on any plan and no count
        # of rows could tell the two apart.
        held, rows = await self._stored_all()

        # `aclosing`, because a `limit` leaves the walk suspended over an
        # open cursor, and the database is closed before an uncollected
        # generator is finalised.
        async with aclosing(rows) as source:
            if await self._storage.coverage.is_complete(
                scope, held, features=self._wanted(**features),
            ):
                LOG.debug(
                    "serving %d stored %ss", held, self.ENTITY,
                )
                # `islice` cannot take an async iterator, so the cap is
                # counted here.
                served = 0
                async for record in source:
                    if limit is not None and served >= limit:
                        break
                    yield record
                    served += 1
                return

        async for record in self.fetch_all(
            limit=limit, stored_ok=True, **features,
        ):
            yield record

    def fetch_all(
        self,
        *,
        limit:     int | None = None,
        stored_ok: bool = False,
        **features: Any,
    ) -> AsyncIterator[ModelT]:
        """Walk every page of the namespace's whole collection.

        No coverage row is read: `get_all` is the call that prefers
        storage. `stored_ok` lets stored response bodies answer the
        pages.
        """
        return self._sweep(
            self._url(), limit=limit, stored_ok=stored_ok, **features,
        )

    # Search

    def search(
        self,
        query: SearchQuery[ModelT],
        *,
        local: bool | None = None,
        limit: int | None = None,
    ) -> SearchResults[ModelT]:
        """Return the records matching the query, from the API or storage.

        Pages are requested as they are pulled, so a reader that stops
        short stops the spending. Records paged in from the API are
        written to storage on the way past; no coverage row is written
        either way, because the matches are not the collection. A client
        with no API session takes the database whatever `local` asks
        for. Under a routed ``local=None``, `source` stays `None`
        until the walk starts, because this call is not a coroutine.
        """
        if limit is not None and limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")

        meta: dict[str, Any] = {}

        if self._only_local(query, local):
            return SearchResults(
                self._search_stored(query, meta, limit),
                source = Source.LOCAL,
                meta   = meta,
            )

        # `_http is None` is how every layer below tells a local client
        # from one that can pay for a miss, and it outranks the choice:
        # a client that cannot buy a page has only one source.
        if (
            local is None
            and self.ROUTES_LOCAL
            and self._client._http is not None  # naming: ignore[VIS013]
        ):
            return SearchResults(
                self._routed(query, meta, limit), source=None, meta=meta,
            )

        if local or self._client._http is None:  # naming: ignore[VIS013]
            return SearchResults(
                self._search_stored(query, meta, limit),
                source = Source.LOCAL,
                meta   = meta,
            )

        return SearchResults(
            self._api_search(query, meta, limit),
            source = Source.API,
            meta   = meta,
        )

    async def _routed(
        self,
        query: SearchQuery[ModelT],
        meta:  MutableMapping[str, Any],
        limit: int | None,
    ) -> AsyncIterator[ModelT]:
        """Yield the ``local=None`` walk, choosing its source first.

        The choice reads the database, which `search` cannot await, so
        it is made here and published into `meta` before the first
        record.

        Yields
        ------
        `ModelT`
            Each matching record, from whichever source was chosen.
        """
        local = await self._prefer_local(query)

        if local:
            meta["source"] = Source.LOCAL
            walk = self._search_stored(query, meta, limit)
        else:
            meta["source"] = Source.API
            walk = self._api_search(query, meta, limit)

        async for record in walk:
            yield record

        # Reached only by a walk read to its end, so a `break` leaves
        # `complete` false the way it does on the API path. Only a family
        # whose local rows can be the whole match says so at all.
        if local and self.LOCAL_COMPLETE:
            meta["complete"] = limit is None

    def _api_search(
        self,
        query: SearchQuery[ModelT],
        meta:  MutableMapping[str, Any],
        limit: int | None,
    ) -> AsyncIterator[ModelT]:
        """Return the query as a narrowed sweep of the collection."""
        return self._sweep(
            self._url(),
            query     = query.to_q(),
            limit     = limit,
            stored_ok = True,
            meta      = meta,
        )

    def _search_stored(
        self,
        query: SearchQuery[ModelT],
        meta:  MutableMapping[str, Any],
        limit: int | None = None,
    ) -> AsyncIterator[ModelT]:
        """Return the query against the stored payloads, compiled to SQL.

        Not a coroutine, so a query the compiler refuses raises where
        the search was called rather than where it is first read.

        Returns
        -------
        `AsyncIterator[ModelT]`
            The matching rows, capped at `limit` and stamping `meta`
            with how current they are.
        """
        where, binds = query.to_sql(self.COLUMN)
        return stamped(self._stored_matches(where, binds), meta, limit)

    # Syncs

    async def sync(
        self,
        *,
        entity_id:    str | None = None,
        expansion_id: str | None = None,
        max_age:      timedelta | None = None,
        language:     Language | LanguageCode | str | None = None,
        **features: Any,
    ) -> int:
        """Request records from the API, write them, and return the count.

        One call for three scopes: `entity_id` buys one record through
        `fetch`, `expansion_id` sweeps one expansion's where the family
        serves them, and neither sweeps the whole collection. Nothing
        already stored answers, and only `max_age` can make the call
        spend nothing.

        A collection is counted as it is written and not held in memory,
        so the whole of one costs the same memory here as one page.
        """
        self._require_storage(f"sync_{self.ENTITY}s")
        segment = self._namespace._language_path(language)  # naming: ignore[VIS013]

        if entity_id is not None and expansion_id is not None:
            raise ValueError(
                f"sync one {self.ENTITY} or one expansion's "
                f"{self.ENTITY}s, not both: {self.ENTITY}_id="
                f"{entity_id!r} and expansion_id={expansion_id!r}",
            )

        if entity_id is not None:
            if max_age is not None and await self._stored_is_fresh(
                entity_id, max_age.total_seconds(),
            ):
                LOG.debug(
                    "%s %s is younger than max_age; not synced",
                    self.ENTITY, entity_id,
                )
                return 0
            await self.fetch(entity_id, stored_ok=False, **features)
            return 1

        scope = self._collection_url(expansion_id, segment)

        if max_age is not None and await self._storage.coverage.is_fresh(
            scope, max_age.total_seconds(),
        ):
            LOG.debug("%s was swept within max_age; not synced", scope)
            return 0

        # Counted as they go by rather than collected: a catalogue runs
        # to hundreds of thousands of records, and the count is all a
        # sync hands back.
        synced = 0
        async for _ in self._sweep(scope, stored_ok=False, **features):
            synced += 1
        return synced

    async def sweep[T: BaseModel](
        self,
        scope: str,
        model: type[T],
        write: Callable[[dict[str, Any]], Awaitable[None]],
        *,
        nested:    tuple[str, ...] = (),
        params:    dict[str, Any] | None = None,
        query:     str | None = None,
        limit:     int | None = None,
        stored_ok: bool = False,
        meta:      MutableMapping[str, Any] | None = None,
        served:    Callable[[], Collection[Feature]] = tuple,
    ) -> AsyncIterator[T]:
        """Walk every page of a collection, writing each page as it arrives.

        Each page is requested through the resource's namespace, committed to
        storage, and then validated, so memory use does not grow with the
        size of the collection. A walk that runs to exhaustion and carries no
        `query` also writes a coverage row for `scope`; one abandoned part
        way writes rows without writing that coverage row.

        Parameters
        ----------
        scope : `str`
            The collection's path, which is also the key its coverage row is
            written under. Passed through unchanged.
        model : `type[T]`
            What each record validates into, after it is stored.
        write : `Callable[[dict[str, Any]], Awaitable[None]]`
            The repository call that writes one record. Called inside the
            page's transaction, before anything is validated.
        nested : `tuple[str, ...]`
            Keys holding a record of their own, stamped with the page's own
            moment by `ScrydexResponse.stamp`. Defaults to no keys.
        params : `dict[str, Any]` | `None`
            Query parameters every page carries, over and above `page` and
            `page_size`. `None` sends none.
        query : `str` | `None`
            A ``q`` value to narrow the collection by. A walk carrying one
            writes no coverage row, and the published `total_count` is then
            the match count rather than the collection's size. `None` walks
            the unnarrowed collection.
        limit : `int` | `None`
            How many records to yield. Pages are bought whole, so a limit of
            101 requests 200 records, yields 101 and stores all 200. `None`
            walks the whole collection.
        stored_ok : `bool`
            Whether a stored response body may answer a page instead of a
            new request. Defaults to `False`.
        meta : `MutableMapping[str, Any]` | `None`
            Where the walk publishes `total_count` and `as_of` from the
            first page's envelope, and `complete` once the walk ends.
            `None` publishes nothing.
        served : `Callable[[], Collection[Feature]]`
            The features the coverage row records, called when the walk
            ends rather than before it. Defaults to `tuple`, which reports
            no features.

        Yields
        ------
        `T`
            Each record in the collection, in the order the API paged it.
        """
        held = 0
        page = 1

        page_params: dict[str, Any] = {
            "page_size": PAGE_SIZE,
            **(params or {}),
        }
        if query is not None:
            page_params["q"] = query

        while True:
            response = await self._namespace._request(  # naming: ignore[VIS013]
                scope,
                {"page": page, **page_params},
                stored_ok=stored_ok,
            )
            # Page one is paid for whatever happens, so publishing its count
            # lets a caller price the rest of the walk before committing.
            if meta is not None and page == 1:
                meta["total_count"] = response.total_count
                meta["as_of"] = response.fetched_at

            # Storage holds what the API sent, not what the models made of
            # it, so the page is committed before a record is validated.
            records = [response.stamp(r, *nested) for r in response.data]

            async with self._storage.transaction():
                for record in records:
                    await write(record)

            LOG.debug(
                "stored %d %s from page %d of %s",
                len(records), self.PATH, page, scope,
            )

            # The whole page is stored above; `limit` caps only what the
            # caller is handed. `held` counts pages, so the walk ends on a
            # page boundary.
            for record in (
                records if limit is None else records[:limit - held]
            ):
                yield validate_model(model, record)

            held += len(records)

            # `total_count` is the API's own count of the collection, so a
            # short page does not end the walk; holding all of it does.
            if not records or held >= response.total_count:
                break
            if limit is not None and held >= limit:
                break
            page += 1

        LOG.debug(
            "fetched %d records from %s over %d page(s)", held, scope, page,
        )

        # Reached only by a walk that ran to its end, so `complete`
        # stays false for one abandoned part way.
        if meta is not None:
            meta["complete"] = held >= response.total_count

        # A walk cut short by `limit` left pages unrequested, and one
        # narrowed by a query never covered the collection at all.
        if query is None and held >= response.total_count:
            async with self._storage.transaction():
                await self._storage.coverage.upsert(
                    scope,
                    response.total_count,
                    response.fetched_at,
                    features=served(),
                )

    def _require_storage(self, asked: str) -> None:
        """Raise unless this client was configured with a database.

        Parameters
        ----------
        asked : `str`
            The name of the call being made, quoted in the error.

        Raises
        ------
        `StorageRequiredError`
            If the client's `storage.enabled` is `False`. A local
            client passes, having a database and no API.
        """
        if not self._client.config.storage.enabled:
            raise StorageRequiredError(asked)

    def _only_local(
        self, query: SearchQuery[Any], local: bool | None,
    ) -> bool:
        """Return whether the database is this query's only source.

        Parameters
        ----------
        query : `SearchQuery[Any]`
            The query to route.
        local : `bool` | `None`
            What the caller asked for: `True` the database, `False` the
            API, `None` the SDK's choice.

        Returns
        -------
        `bool`
            `True` if the query carries a filter the API has no form
            for, so that routing takes the database whatever `local`
            asked for. `False` otherwise.

        Raises
        ------
        `QueryError`
            If `local` is `False` and the client can reach the API,
            leaving such a query no source.
        """
        if not query.local_only():
            return False
        reachable = self._client._http is not None  # naming: ignore[VIS013]
        if local is False and reachable:
            raise QueryError(
                "this query carries a filter the API has no form for "
                "-- any_of, none_of or has_all -- so local=False "
                "leaves it no source; search local=True, or "
                "local=None and let it answer from the database",
            )
        return True



class ExpansionScopedResource[ModelT: BaseModel](BaseResource[ModelT]):
    """A resource whose records are also served per expansion.

    Cards and sealed products both live under ``expansions/{id}/`` as
    well as at the namespace's own path, and build that collection's
    URL the same way.
    """

    def expansion_url(
        self, expansion_id: str, *, language: str | None = None,
    ) -> str:
        """Return the path of one expansion's collection of this family.

        The path is also the coverage scope the collection is recorded
        under.

        Parameters
        ----------
        expansion_id : `str`
            The expansion whose records the path names.
        language : `str` | `None`
            A language path segment to insert. `None` builds the
            unsegmented path.

        Returns
        -------
        `str`
            The collection's path, below ``expansions/``.
        """
        return self._namespace._url(
            "expansions", expansion_id, self.PATH, language=language,
        )

    def _collection_url(
        self, expansion_id: str | None, language: str | None,
    ) -> str:
        """Return the path of the collection a sync covers.

        Parameters
        ----------
        expansion_id : `str` | `None`
            The expansion to confine the collection to. `None` is the
            namespace's whole collection.
        language : `str` | `None`
            A language path segment to insert, as `_url` takes it.

        Returns
        -------
        `str`
            The collection's path, which is also its coverage scope.
        """
        if expansion_id is None:
            return self._url(language=language)
        return self.expansion_url(expansion_id, language=language)


async def stamped[T](
    rows:  AsyncGenerator[T, None],
    meta:  MutableMapping[str, Any],
    limit: int | None = None,
) -> AsyncIterator[T]:
    """Yield a local walk's rows, publishing how current they are.

    Parameters
    ----------
    rows : `AsyncGenerator[T, None]`
        The rows to yield. Closed when the walk ends or is abandoned.
    meta : `MutableMapping[str, Any]`
        Where the newest `fetched_at` among the rows yielded is
        published, under `as_of`.
    limit : `int` | `None`
        How many rows to yield. `None` yields all of them.

    Yields
    ------
    `T`
        Each row, in the order the rows arrived.
    """
    served = 0
    # `aclosing`, because a `limit` -- or a reader that stops short --
    # leaves this suspended over an open cursor, and the database is
    # closed before an uncollected generator is finalised.
    async with aclosing(rows) as source:
        async for row in source:
            if limit is not None and served >= limit:
                break
            stamped = getattr(row, "fetched_at", None)
            if stamped is not None and (
                meta.get("as_of") is None or stamped > meta["as_of"]
            ):
                meta["as_of"] = stamped
            yield row
            served += 1


async def each[T](rows: Awaitable[Sequence[T]]) -> AsyncGenerator[T, None]:
    """Yield each item of an awaited sequence, one at a time.

    Parameters
    ----------
    rows : `Awaitable[Sequence[T]]`
        A read that answers with a whole sequence.

    Yields
    ------
    `T`
        Each item, in the order the sequence holds them.
    """
    for row in await rows:
        yield row
