"""Holds the sealed products resource shared by the games with one.

What differs between games is the model a product validates into and
the repository its rows are read from. The retrieval contract, the page
walk and the coverage bookkeeping are `BaseResource`'s, and are
recorded in ``docs/resources.md``.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from scrydex.models import ProductEntity
from scrydex.storage import ProductRepository
from .resource import ExpansionScopedResource

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Sequence
    from typing import Any
    from .namespace import Namespace


__all__ = (
    "ProductsResource",
)


LOG = logging.getLogger(__name__)


class ProductsResource[ProductT: ProductEntity](
    ExpansionScopedResource[ProductT]
):
    """``GET /{tcg}/v1/sealed[/{id}]`` and ``expansions/{id}/sealed``.

    Generic over the namespace's product model, which the namespace
    passes to the constructor. Rows are read and written through the
    `ProductRepository` this builds on the host beneath its namespace,
    which is also what writes the expansion a product carries.

    A product embeds its expansion, which is stamped with the page's own
    moment; it asks for no ``include`` and records no features on its
    coverage row. A ``local=None`` search takes the API and says so
    before the walk starts, because products of an expansion are
    released over time and storage can never claim to hold every
    product there is.

    Notes
    -----
    ``docs/api-endpoints.md`` records which of these paths are
    documented; the collections are written here against the paths both
    games use, and a path the API does not serve raises `NotFoundError`
    on the first call.
    """

    # The API serves sealed products at /sealed/{id}; the SDK calls the
    # shape a product, which is what the model is named after.
    PATH   = "sealed"
    ENTITY = "product"
    NESTED = ("expansion",)

    _repository: ProductRepository[ProductT]

    def __init__(
        self,
        namespace: Namespace[Any, Any, Any],
        model:     type[ProductT] | None = None,
    ) -> None:
        super().__init__(namespace, model)
        connection       = self._storage.connection
        self._repository = ProductRepository(
            connection, self._prefix, self.model, self._ttl,
        )

    # Repository bindings

    async def _stored(
        self, entity_id: str, **features: bool,
    ) -> ProductT | None:
        product: ProductT | None = await self._repository.get_product(
            entity_id,
        )
        return product

    async def _write(self, record: dict[str, Any]) -> None:
        await self._repository.upsert_product(record)

    async def _stored_all(self) -> tuple[int, AsyncGenerator[ProductT, None]]:
        held: int = await self._repository.count_products()
        return held, self._repository.get_all_products()

    def _stored_matches(
        self, where: str, binds: Sequence[Any],
    ) -> AsyncGenerator[ProductT, None]:
        rows: AsyncGenerator[ProductT, None] = (
            self._repository.search_products(where, binds)
        )
        return rows

    async def _stored_is_fresh(self, entity_id: str, max_age: float) -> bool:
        fresh: bool = await self._repository.product_is_fresh(
            entity_id, max_age,
        )
        return fresh

    # Products of an expansion

    async def get_by_expansion(self, expansion_id: str) -> list[ProductT]:
        """Return every sealed product in the expansion, preferring
        storage.

        Answers from storage when a coverage row vouches for the whole
        set against a live count of the rows, and hands off to
        `fetch_by_expansion` otherwise. A partly held set is walked in
        full: paging is offset-based over the whole set, so the products
        already stored sit inside pages that are requested anyway.
        """
        scope = self.expansion_url(expansion_id)
        held  = await self._repository.get_expansion_products(expansion_id)

        if await self._storage.coverage.is_complete(scope, len(held)):
            LOG.debug(
                "served %d products of expansion %s from storage",
                len(held), expansion_id,
            )
            return held

        return await self.fetch_by_expansion(expansion_id, stored_ok=True)

    async def fetch_by_expansion(
        self,
        expansion_id: str,
        *,
        stored_ok: bool = False,
    ) -> list[ProductT]:
        """Walk the pages of one expansion's products and return them.

        An expansion holds a few dozen products, so the walk is
        collected rather than yielded. `stored_ok` lets stored response
        bodies answer the pages.
        """
        return [
            product async for product in self._sweep(
                self.expansion_url(expansion_id), stored_ok=stored_ok,
            )
        ]
