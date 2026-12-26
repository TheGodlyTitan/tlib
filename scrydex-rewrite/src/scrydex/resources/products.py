from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from scrydex.models import ProductEntity

from .resource import Resource

if TYPE_CHECKING:
    from scrydex.api import GameAPI
    from scrydex.fetch import Fetcher
    from scrydex.storage import ProductRepository, ScrydexStorage


__all__ = (
    "ProductsResource",
)


class ProductsResource[ProductT: ProductEntity](Resource[ProductT]):
    """One game's sealed products."""

    # An expansion's products come out over time, so what is held is never
    # known to be every match.
    ROUTED: ClassVar[bool] = False

    def __init__(
        self,
        game:       GameAPI,
        repository: ProductRepository[ProductT],
        storage:    ScrydexStorage,
        fetcher:    Fetcher,
    ) -> None:
        super().__init__(game.sealed, repository, storage, fetcher)
        self._expansions = game.expansions

    async def get_in_expansion(self, expansion_id: str) -> list[ProductT]:
        """Return one expansion's products, buying the pages not held."""
        return await self._get_in_expansion(
            self._expansions.sealed.bind(expansion_id=expansion_id),
            expansion_id,
            None,
        )
