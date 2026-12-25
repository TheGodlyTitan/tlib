from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
import json

from scrydex.models import ExpansionEntity

from .entity_repository import EntityRepository

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Collection
    from scrydex.account import Feature


__all__ = (
    "ExpansionRepository",
)


class ExpansionRepository[ExpansionT: ExpansionEntity](
    EntityRepository[ExpansionT],
):
    """A game's expansions, including those a card or product carried."""

    KIND: ClassVar[str] = "expansions"

    async def upsert(
        self,
        payload: dict[str, Any],
        *,
        served:   Collection[Feature] = (),
        replayed: bool = False,
    ) -> bool:
        """Store an expansion."""
        values = {
            "id":         payload["id"],
            "data":       json.dumps(payload),
            "fetched_at": payload["fetched_at"],
        }
        return await self._write(values, {}, replayed)
