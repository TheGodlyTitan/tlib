from __future__ import annotations
from typing import TYPE_CHECKING
import math

from scrydex.account import AccountNamespace, PlanAccess
from scrydex.api import ApiClient
from scrydex.fetch import Fetcher
from scrydex.storage import ScrydexStorage

if TYPE_CHECKING:
    from endpoint import AsyncTransport
    from scrydex.config import ScrydexConfig


__all__ = (
    "Runtime",
)


# GAP-07, GAP-08: an Endpoint client cannot also be one of its components, and
# a component cannot see its client, so what they share is held here.
class Runtime:
    """What every namespace of one client shares.

    Parameters
    ----------
    transport : `AsyncTransport` | `None`
        What sends the requests. `None` uses Endpoint's own.

    Attributes
    ----------
    api : `ApiClient`
        The session with the API.
    storage : `ScrydexStorage`
        The database, held in memory if storage is disabled.
    account : `AccountNamespace`
        The account behind the credentials.
    access : `PlanAccess`
        The account's plan.
    fetcher : `Fetcher`
        Gets answers from the API or from stored bodies.
    entity_ttl : `float`
        Seconds before a row stops answering.
    """

    def __init__(
        self,
        config:    ScrydexConfig,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        settings = config.storage
        ttl      = settings.entity_ttl

        self.config     = config
        self.entity_ttl = math.inf if ttl is None else ttl.total_seconds()

        self.api     = ApiClient(config, transport=transport)
        self.storage = ScrydexStorage(
            settings.resolve_db_path() if settings.enabled else ":memory:",
            max_response_bytes=settings.max_response_bytes,
        )
        self.account = AccountNamespace(self.api)
        self.access  = PlanAccess(self.account, config.plan)
        self.fetcher = Fetcher(
            self.api, self.storage, self.access, settings.endpoint_ttl,
        )

    async def close(self) -> None:
        """Close the session and the database. A second call does nothing."""
        try:
            await self.api.close()
        finally:
            await self.storage.close()
