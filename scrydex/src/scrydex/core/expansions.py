"""Holds the expansions resource shared by every namespace that has one.

What differs between games is the model an expansion validates into.
The retrieval contract, the page walk and the coverage bookkeeping are
`BaseResource`'s, and are recorded in ``docs/resources.md``.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.models import ExpansionEntity
from scrydex.storage import ExpansionRepository
from .resource import BaseResource, each

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Sequence
    from typing import Any
    from scrydex.query import SearchQuery
    from .namespace import Namespace


__all__ = (
    "ExpansionsResource",
)


AUTO_MAX_AGE = 24 * 60 * 60
"""How old a stored expansion list may be and still answer a
``local=None`` search, in seconds.

An expansion collection is never permanently complete the way an
expansion's cards are: the API may hold a set storage has never seen,
and no count of rows can tell. A free answer here is therefore bounded
by age rather than vouched for by a count.
"""


class ExpansionsResource[ExpansionT: ExpansionEntity](
    BaseResource[ExpansionT]
):
    """``GET /{tcg}/v1/expansions[/{id}]`` for one namespace.

    Generic over the namespace's expansion model, which the namespace
    passes to the constructor. Rows are read and written through the
    `ExpansionRepository` this builds on the host beneath its namespace,
    which is not the one a card or a product writes its carried
    expansion through: that one is held by the repository doing the
    carrying, and reads nothing back.

    An expansion embeds no nested record, asks for no ``include`` and
    records no features on its coverage row.

    Notes
    -----
    ``docs/api-endpoints.md`` records which games the collection is
    documented for; it is written here against the path every namespace
    uses, and a namespace the API does not serve it for raises
    `NotFoundError` on the first call.
    """

    PATH         = "expansions"
    ENTITY       = "expansion"
    ROUTES_LOCAL = True

    _repository: ExpansionRepository[ExpansionT]

    def __init__(
        self,
        namespace: Namespace[Any, Any, Any],
        model:     type[ExpansionT] | None = None,
    ) -> None:
        super().__init__(namespace, model)
        connection       = self._storage.connection
        self._repository = ExpansionRepository(
            connection, self._prefix, self.model, self._ttl,
        )

    # Repository bindings

    async def _stored(
        self, entity_id: str, **features: bool,
    ) -> ExpansionT | None:
        expansion: ExpansionT | None = await self._repository.get_expansion(
            entity_id,
        )
        return expansion

    async def _write(self, record: dict[str, Any]) -> None:
        await self._repository.upsert_expansion(record)

    async def _stored_all(
        self,
    ) -> tuple[int, AsyncGenerator[ExpansionT, None]]:
        # Read whole and counted from the read: the collection is a few
        # hundred rows, and the repository has no count of its own.
        held: list[ExpansionT] = (
            await self._repository.get_all_expansions()
        )

        async def rows() -> AsyncGenerator[ExpansionT, None]:
            for expansion in held:
                yield expansion

        return len(held), rows()

    def _stored_matches(
        self, where: str, binds: Sequence[Any],
    ) -> AsyncGenerator[ExpansionT, None]:
        return each(self._repository.search_expansions(where, binds))

    async def _stored_is_fresh(self, entity_id: str, max_age: float) -> bool:
        fresh: bool = await self._repository.expansion_is_fresh(
            entity_id, max_age,
        )
        return fresh

    # Hooks

    async def _prefer_local(self, query: SearchQuery[ExpansionT]) -> bool:
        """Return whether a stored answer is current enough to be free.

        A local answer reports ``complete=False`` however much of the
        match it returned, because an expansion collection is never
        permanently complete; see `AUTO_MAX_AGE`, which is also what
        bounds the choice made here.

        Parameters
        ----------
        query : `SearchQuery[ExpansionT]`
            The query to judge.

        Returns
        -------
        `bool`
            `True` where every term is mode-stable and the collection's
            coverage row is younger than `AUTO_MAX_AGE`.
        """
        return query.mode_stable() and await (
            self._storage.coverage.is_fresh(self._url(), AUTO_MAX_AGE)
        )
