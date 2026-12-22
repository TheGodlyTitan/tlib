"""Lifecycle and shared construction. docs/reference/clients.md owns both.

A client owns one transport, one cache handle and one usage manager, builds
all three once, and is responsible for releasing them. It is also the only
stratum that may construct them: a resource receives them.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from ..cache import CacheManager
from ..config import ScrydexConfig
from ..http import HTTPClient
from ..usage import UsageInfo, UsageManager

if TYPE_CHECKING:
    # Annotation only. The surface stratum may construct the transport, but
    # it has no reason to import httpx at runtime to do it.
    import httpx

__all__ = ("AbstractClient",)


class AbstractClient(ABC):
    """Importable and documented, and meant to be inherited rather than built.

    ``__init__`` performs no I/O. Usage synchronisation is the first thing
    that does, and it happens on entering the context or on the first
    request, so constructing a client cannot raise a network error.

    Every keyword beyond the two credentials goes to
    :meth:`ScrydexConfig.resolve`, which is where config.md's precedence
    chain lives; nothing here declares a default of its own.
    """

    def __init__(
        self,
        api_key: str | None = None,
        team_id: str | None = None,
        *,
        file: str | Path | dict[str, Any] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        **options: Any,
    ) -> None:
        self._config = ScrydexConfig.resolve(
            api_key=api_key, team_id=team_id, file=file, **options
        )
        self._http = HTTPClient(self._config, transport=transport)
        self._cache = CacheManager(self._config.cache)
        self._usage = UsageManager(self._config, self._http)
        self._closed = False
        self._attach()

    @abstractmethod
    def _attach(self) -> None:
        """Build the resource namespaces over the infrastructure above.

        The one thing a subclass has to supply, which is why the signature
        and the lifecycle are not repeated once per domain.
        """

    @property
    def cache(self) -> CacheManager:
        """The cache manager, for ``await client.cache.clear()``."""
        return self._cache

    async def usage(self) -> UsageInfo:
        """The account's live figures. Free, and never served from a cache."""
        return await self._usage.usage()

    def usage_report(self) -> str:
        """The local tracking report. Synchronous: it performs no I/O."""
        return self._usage.usage_report()

    async def close(self) -> None:
        """Release the transport and the cache connection. Idempotent.

        Using a closed client raises rather than reconnecting, which is the
        transport's and the cache's own behaviour and not re-implemented
        here.
        """
        if self._closed:
            return
        self._closed = True
        await self._usage.close()
        await self._http.close()
        await self._cache.close()

    async def __aenter__(self) -> Self:
        await self._usage.sync()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()
