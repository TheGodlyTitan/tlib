from __future__ import annotations
from typing import TYPE_CHECKING, Any
import asyncio
import logging

from scrydex.errors import PlanAccessError
from scrydex.api import ScrydexResponse
from scrydex.storage import API_VERSION
from scrydex.utils import SharedCalls, utcnow

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Collection
    from datetime import timedelta
    from scrydex.account import Feature, PlanAccess
    from scrydex.api import ApiClient, ApiRequest
    from scrydex.storage import EntityRepository, ScrydexStorage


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

    Attributes
    ----------
    calls : `SharedCalls`
        Keeps several tasks from each buying the same answer. Its keys are
        those of the requests.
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
        # Another task may ask for less, which the plan does include.
        self.calls    = SharedCalls(own=(PlanAccessError,))
        self._saving: set[asyncio.Future[None]] = set()

    async def settle(self) -> None:
        """Wait until every answer that has arrived is stored."""
        while self._saving:
            await asyncio.wait(self._saving)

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
        self,
        request:    ApiRequest,
        features:   Collection[Feature]          = (),
        repository: EntityRepository[Any] | None = None,
        keep:       Callable[[ScrydexResponse], Awaitable[None]] | None = None,
    ) -> tuple[ScrydexResponse, dict[str, bool]]:
        """Send a request, and store its body and rows before returning.

        They are stored before any model reads them, so a record the models
        reject is still held (GAP-02).

        Parameters
        ----------
        features
            What the plan must include. It is checked before sending.
        repository
            Where the records are rows. `None` stores only the body.
        keep
            Stores what else the answer brings, in the same transaction. It
            runs again if a cancellation rolled that back.

        Returns
        -------
        `tuple[ScrydexResponse, dict[str, bool]]`
            The answer, and the rows as `EntityRepository.store` returns
            them.

        Raises
        ------
        `LocalOnlyError`
            If the client is offline.
        `PlanAccessError`
            If the plan lacks a feature.
        `APIError`
            If the request fails.
        `StorageError`
            If the answer cannot be stored.
        """
        self._api.require_session(request.path)
        await self._access.require(*features)
        # Free, and proves the credentials before a billed request.
        await self._access.read()
        # As a writer, since a mark that is then undone frees its number.
        async with self._storage.transaction():
            marked = await self._storage.marks.last()
        response = await self._api.send(request)

        # The answer is paid for, so a cancelled caller is held up until it
        # is stored. Each cancellation rolls the attempt back.
        cancelled: asyncio.CancelledError | None = None
        saved = asyncio.get_running_loop().create_future()
        self._saving.add(saved)
        try:
            while True:
                try:
                    rows = await self._save(
                        response, repository, keep, marked,
                    )
                    break
                except asyncio.CancelledError as exc:
                    cancelled = exc
                except Exception:
                    if cancelled is None:
                        raise
                    # The caller was told to stop, which no error may hide.
                    LOG.exception("the answer to %s was lost", request.key)
                    break
        finally:
            self._saving.discard(saved)
            saved.set_result(None)
        if cancelled is not None:
            raise cancelled
        return response, rows

    async def _save(
        self,
        response:   ScrydexResponse,
        repository: EntityRepository[Any] | None,
        keep:       Callable[[ScrydexResponse], Awaitable[None]] | None,
        marked:     int,
    ) -> dict[str, bool]:
        """Store a body and its rows, or neither.

        An event between the two would otherwise be forgotten.
        """
        async with self._storage.transaction():
            await self._storage.responses.upsert(
                response.to_stored(API_VERSION),
            )
            if keep is not None:
                await keep(response)
            if repository is None:
                return {}
            rows = await repository.store(response, served=self.served)
            await self._storage.apply_marks(repository.prefix, rows, marked)
            return rows
