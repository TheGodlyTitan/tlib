from __future__ import annotations
from typing import TYPE_CHECKING
import asyncio
import logging

from scrydex.api import ScrydexResponse
from scrydex.storage import API_VERSION
from scrydex.utils import utcnow

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import timedelta
    from scrydex.account import Feature, PlanAccess
    from scrydex.api import ApiClient, ApiRequest
    from scrydex.storage import ScrydexStorage


__all__ = (
    "Fetcher",
)


LOG = logging.getLogger(__name__)


# GAP-01: Endpoint's cache only checks with the API whether a stored answer
# still holds, so answering from a stored body is done here.
class Fetcher:
    """Answers a request from storage, or sends it and keeps the body.

    Parameters
    ----------
    ttl : `timedelta` | `None`
        How long a stored body may answer. `None` is for ever.
    """

    def __init__(
        self,
        api:     ApiClient,
        storage: ScrydexStorage,
        access:  PlanAccess,
        ttl:     timedelta | None,
    ) -> None:
        self._api     = api
        self._storage = storage
        self._access  = access
        self._ttl     = ttl

    @property
    def offline(self) -> bool:
        """Whether nothing can be bought."""
        return self._api.offline

    @property
    def served(self) -> frozenset[Feature]:
        """What the plan serves with each record, as far as it is known."""
        plan = self._access.plan
        return frozenset() if plan is None else plan.features

    async def find(self, request: ApiRequest) -> ScrydexResponse | None:
        """Return the stored answer, or `None` if there is none or it aged."""
        stored = await self._storage.responses.get(request.key)
        if stored is None:
            return None
        if self._ttl is not None and utcnow() - stored.fetched_at > self._ttl:
            return None
        LOG.debug("found a stored answer to %s", request.key)
        return ScrydexResponse.from_stored(stored)

    async def buy(
        self, request: ApiRequest, features: Collection[Feature] = (),
    ) -> ScrydexResponse:
        """Send a request, and store its body before returning it.

        The body is stored before anything reads the records in it, so one
        the models reject is still held (GAP-02).

        Parameters
        ----------
        features
            What the plan must include. It is checked before sending.

        Raises
        ------
        `LocalOnlyError`
            If the client is offline.
        `PlanAccessError`
            If the plan lacks a feature.
        `APIError`
            If the request fails.
        """
        self._api.require_session(request.path)
        await self._access.require(*features)
        # Free, and proves the credentials before a billed request.
        await self._access.read()
        response = await self._api.send(request)

        saving = asyncio.ensure_future(self._save(response))
        try:
            await asyncio.shield(saving)
        except asyncio.CancelledError:
            # The answer is paid for, so the caller is held up until it is
            # stored.
            await saving
            raise
        return response

    async def _save(self, response: ScrydexResponse) -> None:
        async with self._storage.transaction():
            await self._storage.responses.upsert(
                response.to_stored(API_VERSION),
            )
