"""The seven ordered steps of docs/reference/resources.md, written once.

A resource is the only place in the SDK that composes the cache, the usage
manager and the transport into a request, and it is thin: steps 1 to 6 are
identical for every resource in every domain, so they are here, and a
concrete resource supplies five declarations and nothing else.

The one property the strata exist to protect is a property of this file:
there is no route from a resource to the transport that skips the cache
and the usage manager, because ``_request`` is the only coroutine that
touches the transport and it reserves before it sends.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from ..cache import CacheManager, CacheTier
from ..cache.manager import cache_key
from ..errors import ModelValidationError
from ..http import HTTPClient
from ..models import ScrydexModel
from ..usage import Feature, UsageManager
from .local import LOCAL_PAGE_SIZE, LocalResult

__all__ = ("Resource",)


class Resource[T: ScrydexModel]:
    """Generic over its domain model, so a domain supplies a type argument.

    The five declarations a concrete resource makes:

    ====================  =======================================
    ``path``              where the data lives, ``domain/v1/name``
    ``model``             what it becomes
    ``tier``              how long it keeps
    ``credits``           what it costs, per request
    ``requires``          what plan it needs, or ``None``
    ====================  =======================================

    The domain and resource names the cache key and the usage report need
    are derived from ``path`` rather than declared, so the five above are
    the whole of a resource. Anything a resource needs beyond them is a
    sign this class is missing something.
    """

    path: str
    model: type[T]
    tier: CacheTier
    credits: int | None
    requires: Feature | None = None

    def __init__(
        self,
        http: HTTPClient,
        cache: CacheManager,
        usage: UsageManager,
        *,
        language: str | None = None,
    ) -> None:
        self._http = http
        self._cache = cache
        self._usage = usage
        self._language = language
        segments = self.path.strip("/").split("/")
        self.domain = segments[0]
        self.resource = segments[-1]
        # The API version, which is a segment of the cache key and a column
        # of every entity row: without it two versions of one resource
        # collide, and the row served is whichever was written last.
        self.api_version = segments[1] if len(segments) > 2 else ""
        # What the usage report groups by, and what a tier override names.
        self.endpoint = f"{self.domain}/{self.resource}"
        # What this resource's records project into, if the model declares
        # it. Declared on the model rather than here, because a resource
        # already declares its model and resources.md says five
        # declarations and nothing else.
        cache.register_projection(self.domain, self.resource, self.model)

    async def get(
        self,
        id: str,
        *,
        language: str | None = None,
        fallback: bool = True,
    ) -> T | None:
        """Cache first, then the API. The recommended method (D-1).

        Three steps, in cost order: the record this exact request wrote,
        then the entity row that any response carrying this record left
        behind, then the API. The middle one is what stops the SDK paying
        again for a card that arrived inside a collection page — which was
        every card in a seeded cache, because a page is keyed by the page
        and not by what it holds.

        Returns ``None`` only with ``fallback=False``, which never sends:
        with the fallback enabled a missing record raises ``NotFoundError``,
        because the API answered and the answer was negative.
        """
        language = language or self._language
        
        key = cache_key(
            self.domain,
            self.resource,
            id,
            version=self.api_version,
            language=language,
        )
        
        cached = await self._cache.get(key)
        if cached is not None:
            self._usage.record_cache_hit()
            return self._validate(cached)
        
        projected = await self._cache.entity(
            self.model,
            id,
            api_version=self.api_version,
            language=language,
        )
        if projected is not None:
            self._usage.record_cache_hit()
            return self._validate(projected)

        self._usage.record_cache_miss()
        
        if not fallback:
            return None
        payload = await self._request(
            self._url(id, language), key, write=True
        )
        
        return self._validate(payload)

    async def fetch(
        self,
        identifier: str,
        *,
        language: str | None = None,
        refresh: bool = True,
    ) -> T:
        """Always one request. The cache is not consulted, not even for expiry.

        ``refresh=False`` leaves the cache untouched, for a one-off lookup
        that must not disturb a curated one. It does not suppress usage
        tracking: the request happened.
        """
        language = language or self._language
        key = cache_key(
            self.domain,
            self.resource,
            identifier,
            version=self.api_version,
            language=language,
        )
        payload = await self._request(
            self._url(identifier, language), key, write=refresh
        )
        return self._validate(payload)

    async def local(
        self,
        *,
        language: str | None = None,
        page: int = 1,
        page_size: int = LOCAL_PAGE_SIZE,
        sort: str | None = None,
        descending: bool = False,
        **filters: Any,
    ) -> LocalResult[T]:
        """Filter, sort and page what is on disk. Nothing is ever sent.

        The rows come back inside a :class:`LocalResult` with the coverage
        of this resource attached, so a caller cannot read them without
        the state being present. It is the cache's second job, and the only
        method on a resource that does not reach the API at all — not on a
        miss, not on an empty result, not ever.

        ``**filters`` takes the columns the model declares, and a name that
        is not one of them is a ``ValueError``. That is the same guarantee
        ``_page_params`` gets from naming its parameters: the API ignores a
        parameter it does not recognise and serves the unfiltered page at
        full cost, and a local filter must not learn the habit of answering
        a question it misread.

        ``language`` decides which coverage row applies as well as which
        rows match. With none given there is nothing to look coverage up
        by, and the result says ``unknown`` rather than borrowing a figure
        from a language the caller did not ask about.
        """
        if page < 1:
            raise ValueError(f"page: {page} is not a page number; the first is 1")
        if page_size < 1:
            raise ValueError(f"page_size: {page_size} is not a size")
        language = language or self._language
        records, total = await self._cache.entities(
            self.model,
            filters={"language_code": language, **filters},
            api_version=self.api_version,
            sort=sort,
            descending=descending,
            limit=page_size,
            offset=(page - 1) * page_size,
        )
        found = await self._cache.coverage(
            domain=self.domain,
            resource=self.resource,
            language=language or "",
            scope="all",
        )
        return LocalResult(
            data=[self.model.model_validate(record) for record in records],
            coverage=found[0],
            page=page,
            page_size=page_size,
            count=len(records),
            total_count=total,
        )

    async def _request(
        self,
        url: str,
        key: str,
        *,
        params: dict[str, Any] | None = None,
        write: bool,
    ) -> Any:
        """Steps 3 to 6, in the order resources.md puts them in.

        The raw payload, which the caller validates: step 7 is a record for
        :meth:`get` and a page for a collection, and those are the only two
        things that differ between them.

        The reservation is reconciled in a ``finally`` because a failed
        request bills: the hold has to be settled against the attempts the
        transport actually made, whatever it raised. The cache is written
        before validation is attempted, so a response the models cannot
        parse is still a response the account keeps.
        """
        reservation = await self._usage.reserve(
            endpoint=self.endpoint, cost=self.credits, feature=self.requires
        )
        try:
            payload = await self._http.get(
                url, params=params, reservation=reservation
            )
        finally:
            await self._usage.reconcile(reservation)
        if write:
            await self._cache.set(
                key, payload, tier=self.tier, resource=self.endpoint
            )
        return payload

    def _url(
        self,
        identifier: str | None,
        language: str | None,
        collection: str | None = None,
    ) -> str:
        """``/domain/v1[/language]/resource[/identifier]``.

        The language is a path segment after the version, which is the one
        shape api-endpoints.md records, and Pokémon is the only domain
        known to have it.

        ``collection`` replaces the resource segment, which is what the
        sub-resource endpoint needs: a card reached through
        ``expansions/{id}/cards`` is served by the cards resource and is
        not at the cards path.
        """
        domain, version, *rest = self.path.strip("/").split("/")
        tail = collection.strip("/").split("/") if collection else rest
        segments = [domain, version, *([language] if language else []), *tail]
        if identifier:
            segments.append(identifier)
        return "/" + "/".join(segments)

    def _validate(self, payload: Any) -> T:
        """Step 7. The envelope comes off here and nowhere else.

        Unwrapping ``data`` is also what drops ``_cache_metadata``: the
        block is a sibling of ``data``, not inside it, and the transport
        deliberately left it in place so the cache could keep it.
        ``raw_data`` is the whole payload, unmodified, envelope included.
        """
        try:
            record = payload["data"]
        except (TypeError, KeyError) as exc:
            raise ModelValidationError(
                f"{self.endpoint}: the response carries no data envelope",
                raw_data=payload,
                validation_error=exc,
                model=self.model,
            ) from exc
        try:
            return self.model.model_validate(record)
        except ValidationError as exc:
            raise ModelValidationError(
                f"{self.endpoint}: {self.model.__name__} could not parse the "
                f"response; it is in the cache and in raw_data",
                raw_data=payload,
                validation_error=exc,
                model=self.model,
            ) from exc
