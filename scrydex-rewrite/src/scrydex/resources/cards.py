from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from scrydex.errors import LibraryError
from scrydex.models import CardEntity

from .resource import Resource

if TYPE_CHECKING:
    from collections.abc import Collection
    from scrydex.account import Feature
    from scrydex.api import GameAPI
    from scrydex.fetch import Fetcher
    from scrydex.query import SearchQuery
    from scrydex.storage import CardRepository, ScrydexStorage


__all__ = (
    "CardsResource",
)


class CardsResource[CardT: CardEntity](Resource[CardT]):
    """One game's cards."""

    INCLUDE:        ClassVar[str]  = "prices,pop_reports"
    LOCAL_COMPLETE: ClassVar[bool] = True

    def __init__(
        self,
        game:       GameAPI,
        repository: CardRepository[CardT],
        storage:    ScrydexStorage,
        fetcher:    Fetcher,
    ) -> None:
        super().__init__(game.cards, repository, storage, fetcher)
        self._expansions = game.expansions

    async def get_in_expansion(
        self,
        expansion_id: str,
        limit:        int | None = None,
        *,
        features: Collection[Feature] = (),
    ) -> list[CardT]:
        """Return one expansion's cards, buying the pages not held."""
        return await self._get_in_expansion(
            self._expansions.cards.bind(expansion_id=expansion_id),
            expansion_id,
            limit,
            features,
        )

    async def _prefer_local(self, query: SearchQuery[CardT]) -> bool:
        """Return whether every term means the same in both places, and every
        expansion the query is confined to is held whole.
        """
        if not query.mode_stable():
            return False
        scope = query.scope()
        if not scope:
            return False
        for expansion_id in sorted(scope):
            try:
                pages = self._expansions.cards.bind(expansion_id=expansion_id)
                held  = await self._is_held(pages, (), expansion_id)
            except LibraryError:
                # An ID that no path can carry names nothing held.
                return False
            if not held:
                return False
        return True
