from __future__ import annotations
from typing import TYPE_CHECKING
import math

from scrydex.account import AccountNamespace, PlanAccess
from scrydex.api import ApiClient
from scrydex.errors import StorageRequiredError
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
    local : `bool`
        Whether nothing can be fetched. No credentials are read, what the
        database holds is all there is, and it is never pruned on opening.

    Attributes
    ----------
    transport : `AsyncTransport` | `None`
        As given, for the images, which have a session of their own.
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
        local:     bool = False,
    ) -> None:
        settings = config.storage
        ttl      = settings.entity_ttl
        ages     = [each for each in (settings.endpoint_ttl, ttl) if each]

        self.config     = config
        self.transport  = transport
        self.entity_ttl = math.inf if ttl is None else ttl.total_seconds()

        self.api     = ApiClient(config, transport=transport, offline=local)
        self.storage = ScrydexStorage(
            settings.resolve_db_path() if settings.enabled else ":memory:",
            local              = local,
            # A pruned body could not be bought back.
            max_response_bytes = None if local else settings.max_response_bytes,
        )
        self.account = AccountNamespace(self.api)
        self.access  = PlanAccess(self.account, config.plan)
        self.fetcher = Fetcher(
            self.api,
            self.storage,
            self.access,
            # A body older than its rows may be can only write expired ones.
            min(ages, default=None),
        )

    def require_storage(self, asked: str) -> None:
        """Raise if there is no database to keep anything in.

        Raises
        ------
        `StorageRequiredError`
            If the configuration disables storage.
        """
        if not self.config.storage.enabled:
            raise StorageRequiredError(asked)

    async def close(self) -> None:
        """Close the session and the database. A second call does nothing."""
        try:
            await self.api.close()
        finally:
            await self.fetcher.settle()
            await self.storage.close()
