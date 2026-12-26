from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Self
from functools import cached_property
import asyncio
import logging

from scrydex.config import ScrydexConfig
from scrydex.errors import LibraryError
from scrydex.events import EventHub
from scrydex.images import ImageClient
from scrydex.utils import setup_logging

from .runtime import Runtime

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from types import TracebackType
    from endpoint import AsyncTransport
    from scrydex.account import AccountNamespace, Feature, Plan
    from scrydex.events import EventCallback, Event
    from scrydex.lib import TCG
    from scrydex.storage import StorageManager


__all__ = (
    "BaseClient",
)


LOG = logging.getLogger(__name__)


class BaseClient:
    """The configuration, account, database, events and lifetime of a client.

    A subclass can handle events by naming a method after one, such as
    ``on_price_update``.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        The settings. `None` reads them from the environment and the
        defaults.
    transport : `AsyncTransport` | `None`
        What sends the requests, those for images too. It is for tests, and
        `None` uses Endpoint's own. Closing the client closes it too.

    Raises
    ------
    `ConfigError`
        If the API key or the team ID is missing.
    `ValueError`
        If a method starts with ``on_`` and names no event, or does not take
        what the event is called with.
    `TypeError`
        If such a method is not an ``async def``.
    """

    LOCAL: ClassVar[bool] = False
    """Whether the database is the client's only source."""

    def __init__(
        self,
        config: ScrydexConfig | None = None,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        self._runtime = Runtime(
            config or ScrydexConfig(), transport=transport, local=self.LOCAL,
        )
        self._events  = EventHub(
            self.config.webhook,
            self._runtime.storage,
            getattr(self, "GAME", None),
        )
        self._events.handlers.collect(self)

    @property
    def config(self) -> ScrydexConfig:
        """The settings this client runs on."""
        return self._runtime.config

    @property
    def storage(self) -> StorageManager:
        """What inspects, prunes and rebuilds the database."""
        return self._runtime.storage.manage

    @property
    def account(self) -> AccountNamespace:
        """The account behind the API key, and what it has spent."""
        return self._runtime.account

    @property
    def plan(self) -> Plan | None:
        """The account's plan, or `None` until it is first needed."""
        return self._runtime.access.plan

    @cached_property
    def images(self) -> ImageClient:
        """The image downloader and its cache, built on first use.

        Images cost no credits and are sent no credentials.

        Raises
        ------
        `LibraryError`
            If the client was closed before an image was asked for.
        """
        # Built now, its session would never be closed.
        if self._runtime.api.closed:
            raise LibraryError("the client is closed; build a new one")
        return ImageClient(
            self.config.images, transport=self._runtime.transport,
        )

    async def require(self, *features: Feature) -> None:
        """Raise unless the plan includes every named feature.

        Raises
        ------
        `PlanAccessError`
            If the plan lacks one or more of them.
        `LibraryError`
            If the client is closed.
        """
        self._runtime.api.require_runtime()
        await self._runtime.access.require(*features)

    # ── Events ───────────────────────────────────────────────────────────────

    def event(
        self,
        name: str | EventCallback | None = None,
        *,
        tcg:           TCG | None = None,
        expansion_ids: str | Iterable[str] | None = None,
    ) -> EventCallback | Callable[[EventCallback], EventCallback]:
        """Register an event handler, as a decorator.

        Several handlers can share a name, and run in order.

        Parameters
        ----------
        name
            Which event to handle, one of `scrydex.events.EVENT_NAMES`.
            `None` takes the function's own name.
        tcg
            Only events of this game. A client for one game refuses it.
        expansion_ids
            Only events naming one of these expansions. The event then lists
            only those that matched.

        Raises
        ------
        `ValueError`
            If the name is no event, or the handler does not take what the
            event is called with.
        `TypeError`
            If the handler is not an ``async def``.
        `LocalOnlyError`
            If the client has no API session.

        Examples
        --------
        .. code-block:: python

            @client.event
            async def on_raw_price_update(event: PriceUpdate) -> None:
                ...

            @client.event("on_pop_report_update", expansion_ids=["base1"])
            async def watched(event: PopulationUpdate) -> None:
                ...
        """
        self._runtime.api.require_session("event handlers")
        return self._events.handlers.event(
            name, tcg=tcg, expansion_ids=expansion_ids,
        )

    def parse(self, body: bytes, headers: Mapping[str, str]) -> Event:
        """Return the event of a delivery, once proved genuine.

        For an application with its own web server. Pass the result to
        `dispatch`. `run` does both, and leaves out repeated deliveries,
        which this does not.

        Parameters
        ----------
        body
            The body exactly as it arrived. JSON that was decoded and
            encoded again does not match its signature.

        Raises
        ------
        `WebhookSignatureError`
            If it cannot be proved to come from Scrydex. Answer 401.
        `WebhookError`
            If the body is not an event. Answer 400.
        `ConfigError`
            If no webhook secret is configured.
        `LocalOnlyError`
            If the client has no API session.
        """
        self._runtime.api.require_session("webhooks")
        return self._events.receiver.parse(body, headers)

    async def dispatch(self, event: Event) -> None:
        """Mark what an event changed as stale, then call its handlers.

        A handler that reads a changed card therefore buys it again. Nothing
        else here costs a credit. A handler that raises is logged, and the
        others still run.

        Raises
        ------
        `LocalOnlyError`
            If the client has no API session.
        """
        self._runtime.api.require_session("event dispatch")
        await self._events.dispatch(event)

    async def start(self) -> None:
        """Read the plan, then listen for webhooks until cancelled.

        For an event loop that is already running. ``on_ready`` is called
        once the port is open, and the client is closed when this ends.

        Raises
        ------
        `ConfigError`
            If no webhook secret is configured.
        `AuthenticationError`
            If the API rejects the key or the team ID.
        `LocalOnlyError`
            If the client has no API session.
        `LibraryError`
            If the client is closed.
        `OSError`
            If the port cannot be opened.
        """
        # Outside the `try`: an offline client stays open.
        self._runtime.api.require_session("webhooks")
        self._runtime.api.require_runtime()
        try:
            # Raises before anything is sent if no secret is configured.
            _ = self._events.receiver
            await self._runtime.access.read()
            await self._events.serve()
        finally:
            await self.close()

    def run(
        self,
        *,
        log_level:   int | str | None = None,
        log_handler: logging.Handler | None = None,
        root_logger: bool = False,
    ) -> None:
        """Set up logging, then `start`, and block until Ctrl+C.

        For a script that does nothing else. This is the only call that sets
        up logging.

        Parameters
        ----------
        log_level
            The lowest level to log. `None` is `logging.INFO`.
        log_handler
            Used in place of one that writes to the error stream.
        root_logger
            Whether to handle every library's records, and not only this
            SDK's.

        Raises
        ------
        `RuntimeError`
            If an event loop is already running in this thread.
        """
        setup_logging(
            logging.INFO if log_level is None else log_level,
            handler     = log_handler,
            root_logger = root_logger,
        )
        try:
            asyncio.run(self.start())
        except KeyboardInterrupt:
            LOG.info("stopped")

    # ── Lifetime ─────────────────────────────────────────────────────────────

    async def close(self) -> None:
        """Close the sessions and the database. A second call does nothing."""
        # Read off the instance: the property would build one to close it.
        images = vars(self).get("images")
        try:
            if images is not None:
                await images.aclose()
        finally:
            await self._runtime.close()

    async def __aenter__(self) -> Self:
        """Read the plan, for no credit.

        That also proves the credentials, unless the plan is configured and
        nothing has to be sent.
        """
        self._runtime.api.require_runtime()
        # `__aexit__` does not run if this raises.
        try:
            await self._runtime.access.read()
        except BaseException:
            await self.close()
            raise
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc:      BaseException | None,
        tb:       TracebackType | None,
    ) -> None:
        await self.close()
