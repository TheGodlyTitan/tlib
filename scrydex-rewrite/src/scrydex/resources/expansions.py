from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.models import ExpansionEntity

from .resource import Resource

if TYPE_CHECKING:
    from scrydex.query import SearchQuery


__all__ = (
    "ExpansionsResource",
    "AUTO_MAX_AGE",
)


AUTO_MAX_AGE = 24 * 60 * 60
"""Seconds a whole reading of the expansions may answer a search for free.

The API adds expansions, so no stored collection stays complete.
"""


class ExpansionsResource[ExpansionT: ExpansionEntity](Resource[ExpansionT]):
    """One game's expansions."""

    async def _prefer_local(self, query: SearchQuery[ExpansionT]) -> bool:
        if not query.mode_stable():
            return False
        path = self._api.page_request(1, 1).path
        if not await self._storage.coverage.is_fresh(path, AUTO_MAX_AGE):
            return False
        # A row that was pruned or has expired would be missing from the
        # answer.
        return await self._is_held(self._api, ())
