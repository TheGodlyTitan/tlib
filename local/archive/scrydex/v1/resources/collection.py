"""Collections: one page, or every page, from the endpoints that serve them.

Three classes, and which of them a resource gets is how the availability
matrix in docs/reference/api-endpoints.md is enforced. ``sealed`` and
``listings`` are served per identifier and not as a collection, so the
resources that reach them inherit neither mixin and
``client.pokemon.sealed.all()`` is an ``AttributeError`` rather than a 404
that cost a credit.

Every page is a request, a credit and a cache entry of its own. That is the
API's arithmetic rather than a choice made here: a page costs one credit
whatever it holds, measured 2026-11-12, so walking a collection of 48,054
cards costs 481 credits and no pagination setting can reduce it.
"""

from __future__ import annotations

from typing import Any, AsyncIterator, Generator

from pydantic import ValidationError

from ..cache.manager import cache_key
from ..errors import ModelValidationError, PaginationError
from ..models import PaginatedResponse, ScrydexModel
from .base import Resource

__all__ = ("Collection", "CollectionMixin", "ExpansionCardsMixin")

# api-endpoints.md "Pagination": the documented maximum, which is also the
# default, confirmed against /pokemon/v1/cards on 2026-11-11.
MAX_PAGE_SIZE = 100


class Collection[T: ScrydexModel]:
    """Awaited for one page, iterated to walk them all.

    Awaited, it is one :class:`~scrydex.models.PaginatedResponse`; used as
    an ``async for``, it yields models and asks for the next page as it
    needs one. One object with both shapes rather than two method names,
    because the difference is what the caller wants back and not what the
    SDK does: the walk is the awaited form repeated with the page number
    advanced.

    Nothing is sent when this is constructed. ``all()`` returning a
    ``Collection`` is free; awaiting it or iterating it is what spends.
    """

    def __init__(
        self,
        resource: Resource[T],
        *,
        collection: str | None,
        language: str | None,
        params: dict[str, Any],
    ) -> None:
        self._resource = resource
        # The resource segment this collection lives at: the resource's own
        # name for all(), and expansions/{id}/cards for by_expansion(). It
        # is both the tail of the URL and the middle of the cache key.
        self._collection = collection or resource.resource
        self._language = language
        self._params = params

    def __await__(self) -> Generator[Any, None, PaginatedResponse[T]]:
        return self.page(self._params["page"]).__await__()

    def __aiter__(self) -> AsyncIterator[T]:
        return self._walk()

    async def page(self, number: int) -> PaginatedResponse[T]:
        """One page, cache first, exactly as :meth:`Resource.get` is.

        D-1 applies to a page as it does to a record: the cache is read
        first, and a page already paid for is not paid for again. There is
        no ``fallback=False`` and no ``refresh=False`` here — a collection
        takes the recommended path and nothing else, and a caller who wants
        the other rows of that table has a record to ask for.
        """
        resource = self._resource
        params = {**self._params, "page": number}
        key = cache_key(
            resource.domain,
            self._collection,
            version=resource.api_version,
            language=self._language,
            params=params,
        )
        cached = await resource._cache.get(key)
        if cached is not None:
            resource._usage.record_cache_hit()
            return self._validate(cached, number)
        resource._usage.record_cache_miss()
        payload = await resource._request(
            resource._url(None, self._language, self._collection),
            key,
            params=params,
            write=True,
        )
        return self._validate(payload, number)

    async def _walk(self) -> AsyncIterator[T]:
        """Every page from the one asked for, one request at a time.

        The next page is requested only once the current one is exhausted,
        so a caller who breaks out of the loop has paid for the pages they
        read and not for the collection.
        """
        number = self._params["page"]
        while True:
            response = await self.page(number)
            for record in response.data:
                yield record
            if number >= response.total_pages:
                return
            number += 1

    def _validate(self, payload: Any, number: int) -> PaginatedResponse[T]:
        """The collection envelope, which has no ``data`` wrapper to unwrap.

        ``data`` *is* the list here, which is why this does not go through
        :meth:`Resource._validate`: a page is the envelope, and a record
        arrives inside one.
        """
        resource = self._resource
        model = PaginatedResponse[resource.model]  # type: ignore[name-defined]
        try:
            response = model.model_validate(payload)
        except ValidationError as exc:
            raise ModelValidationError(
                f"{resource.endpoint}: page {number} did not parse as a "
                f"collection of {resource.model.__name__}; it is in the "
                f"cache and in raw_data",
                raw_data=payload,
                validation_error=exc,
                model=model,
            ) from exc
        if response.page != number:
            # The API echoes the parameters back, so a page that is not the
            # one asked for means the walk cannot trust its own position —
            # and a walk that cannot is one that repeats or skips pages.
            raise PaginationError(
                f"{resource.endpoint}: page {number} was requested and the "
                f"response says it is page {response.page}"
            )
        return response


def _page_params(page: int, page_size: int) -> dict[str, Any]:
    """The whole documented query vocabulary, validated before it is sent.

    The API ignores a parameter it does not recognise and serves the
    unfiltered page at full cost — measured 2026-11-11, ``page=not-a-number``
    came back as a full hundred records of page one — so a typo that reached
    it would be answered plausibly and wrongly. Naming ``page`` and
    ``page_size`` in the signature rather than taking ``**params`` is what
    rejects the typo: an unrecognised parameter is a ``TypeError`` raised by
    Python before a request object exists. Filtering and sorting are
    undocumented, which is why there is nothing else here to validate.
    """
    if page < 1:
        raise ValueError(f"page: {page} is not a page number; the first is 1")
    if not 1 <= page_size <= MAX_PAGE_SIZE:
        raise ValueError(
            f"page_size: {page_size} is outside 1 to {MAX_PAGE_SIZE}, which "
            "is the documented maximum and also the default"
        )
    return {"page": page, "page_size": page_size}


class CollectionMixin[T: ScrydexModel](Resource[T]):
    """``all()``, for a resource whose API serves the collection.

    A mixin by role rather than by convention: it is inherited by the
    resources api-endpoints.md says serve a collection and left off the
    ones it does not, which is how a resource class ends up stating its own
    availability. It inherits :class:`Resource` so that what it reaches for
    is declared where a reader can see it.
    """

    def all(
        self,
        *,
        page: int = 1,
        page_size: int = MAX_PAGE_SIZE,
        language: str | None = None,
    ) -> Collection[T]:
        """``GET /domain/v1[/language]/resource``. Nothing is sent yet."""
        return Collection(
            self,
            collection=None,
            language=language or self._language,
            params=_page_params(page, page_size),
        )


class ExpansionCardsMixin[T: ScrydexModel](Resource[T]):
    """``by_expansion()``, for the domains that serve the sub-resource.

    Pokémon, One Piece and Riftbound, per api-endpoints.md's matrix. It is
    a mixin rather than a method on the cards resource because the cards
    resource is generic over every domain, and three of the six do not
    serve this endpoint.
    """

    def by_expansion(
        self,
        expansion_id: str,
        *,
        page: int = 1,
        page_size: int = MAX_PAGE_SIZE,
        language: str | None = None,
    ) -> Collection[T]:
        """``GET /domain/v1[/language]/expansions/{id}/cards``.

        A collection of this resource's model served at another resource's
        path, which is the whole of what the mixin adds.
        """
        return Collection(
            self,
            collection=f"expansions/{expansion_id}/{self.resource}",
            language=language or self._language,
            params=_page_params(page, page_size),
        )
