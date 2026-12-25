from __future__ import annotations
from typing import Any, ClassVar, TYPE_CHECKING
import json

from scrydex.models import ProductEntity

from .entity_repository import EntityRepository
from .expansion_repository import ExpansionRepository

if TYPE_CHECKING:
    from collections.abc import Collection
    from scrydex.account import Feature


__all__ = (
    "ProductRepository",
)


class ProductRepository[ProductT: ProductEntity](EntityRepository[ProductT]):
    """A game's sealed products."""

    KIND:   ClassVar[str]             = "products"
    NESTED: ClassVar[tuple[str, ...]] = ("expansion",)
    ORDER:  ClassVar[str]             = "entity.expansion_id, entity.id"

    async def upsert(
        self,
        payload: dict[str, Any],
        *,
        served:   Collection[Feature] = (),
        replayed: bool = False,
    ) -> bool:
        """Store a product and the expansion it carries."""
        values = {
            "id":           payload["id"],
            "expansion_id": payload["expansion"]["id"],
            "data":         json.dumps(payload),
            "fetched_at":   payload["fetched_at"],
        }
        expansions = ExpansionRepository[Any](self._connection, self.prefix)
        await expansions.upsert(payload["expansion"], replayed=replayed)
        return await self._write(values, {}, replayed)
