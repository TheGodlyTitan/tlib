"""Holds the client bases: the runtime a namespace runs on.

`BaseClient` owns the config, the session, the storage and the plan.
`TCGClient` pairs it with one namespace, so that game's own package
can ship a standalone client.

The whole-account clients, `Scrydex` and `LocalScrydex`, live in
`scrydex.clients` instead.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Any, ClassVar, Protocol
from functools import cached_property
import asyncio
import logging

from scrydex.api import (
    ScrydexHTTP,
    USAGE_PATH,
)
from scrydex.errors import (
    LocalOnlyError,
    PlanAccessError,
    UnknownPlanError,
    ConfigError,
)
from scrydex.config import ScrydexConfig
from scrydex.events import EventDispatcher, WebhookReceiver, ReadyEvent
from scrydex.storage import ScrydexStorage
from scrydex.utils import setup_logging
from scrydex.images import ImageClient
from scrydex.account import (
    AccountNamespace,
    Feature,
)
from .namespace import Namespace

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Iterable, Mapping
    from types import TracebackType
    from typing import Self
    from scrydex.events import Event
    from scrydex.account import Plan
    from scrydex.lib import TCG
    from scrydex.storage import StorageManager

    # `...` because `on_ready` takes no argument -- see
    # `scrydex.events.PAYLOAD_FREE_EVENTS`.
    EventCallback = Callable[..., Coroutine[Any, Any, None]]


__all__ = (
    "NamespaceHost",
    "BaseClient",
    "TCGClient",
)


LOG = logging.getLogger(__name__)


STALE_INCLUDES = {
    "on_raw_price_update":    {"raw_prices": True},
    "on_graded_price_update": {"graded_prices": True},
    "on_pop_report_update":   {"pop_reports": True},
}
"""What each event invalidates, as the keyword `mark_stale` takes for it.

Keyed on the event's most specific handler name, which is what tells a
raw price update from a graded one.
"""


class NamespaceHost(Protocol):
    """What a namespace and its resources read from the client beneath them.

    The runtime half of a game's surface, named as what it is asked for
    rather than as `BaseClient`, which is what satisfies it. A member
    keeps its underscore where it is not for end users to call: a
    namespace's instances are an end-user surface, and being read by
    another SDK class does not make a member public.

    `AccountNamespace` is not a `Namespace`, and stays outside this.
    """

    _http: ScrydexHTTP | None
    """The API session, or `None` on a local-only client."""

    _storage: ScrydexStorage
    """The local database: transactions, coverage, and the connection
    every repository is built on."""

    config: ScrydexConfig
    """The settings behind `storage.enabled`, `entity_ttl` and
    `endpoint_ttl`."""

    plan: Plan | None
    """The account's plan, for the feature checks made against it."""

    async def require(self, *features: Feature) -> None:
        """Raise unless the plan reaches every named feature."""
        ...

    async def _read_plan(self) -> Plan:
        """Return the account's plan, reading it at most once."""
        ...


class BaseClient:
    """Owns the config, HTTP session, storage, plan and lifecycle.

    A client is the runtime a namespace runs on: it knows how to open a
    connection and how to close one, and not which namespace is asking.
    """

    config: ScrydexConfig
    """The settings this client runs on.

    The same model on every client. Which half of it a client requires
    is the client's own business: this one reaches the API and so needs
    the credentials, while `LocalScrydex` needs the database instead.
    """

    _http: ScrydexHTTP | None
    """The API session, or `None` on a client that has no API to reach.

    Every other layer reads this to tell a local client from one that
    can pay for a storage miss.
    """

    storage: StorageManager
    """The management surface for the local database.

    Nothing on it runs unless it is called, apart from the
    `max_response_bytes` cap.
    """

    plan: Plan | None
    """The account's plan, which decides what the API will serve.

    `None` only until `_read_plan` fills it in, which happens before the
    client sends anything to the API. An account whose allowance names no
    known plan has to name its plan in the config. A local client takes
    whatever the configuration says and reads it no further, nothing it
    serves being gated on a plan.
    """

    def __init__(self, config: ScrydexConfig | None = None) -> None:
        # Config first: the two hooks below read it.
        self.config   = config or self._default_config()
        self._http    = self._open_session()
        self._storage = self._open_storage()
        # The one public part of the storage layer: inspecting, pruning,
        # rebuilding and compacting the file. The schema and the
        # transactions stay internal.
        self.storage = self._storage.manage
        self._closed = False
        # Configured, or not yet read -- see the attribute above.
        self.plan = self.config.plan

        # Events, scoped to this client's game when it has one.
        # `getattr` because `BaseClient` is built before the namespace
        # half of a `TCGClient`, and only the subclass declares one.
        self._events = EventDispatcher(getattr(type(self), "tcg", None))
        # Handlers declared as `on_*` methods by a subclass, collected
        # here so that `MyClient().run()` needs no registration step and
        # a misspelled one raises where it was written.
        self._events.collect(self)
        self._receiver: WebhookReceiver | None = None

    # The three steps a local client answers differently. Overriding one
    # is how a client shape declares a difference.

    def _default_config(self) -> ScrydexConfig:
        """Return the configuration a client built without one runs on.

        Override to run on another default.
        """
        return ScrydexConfig()

    def _open_session(self) -> ScrydexHTTP | None:
        """Return the API session, or `None` with no API to reach.

        Override to open another session, or none at all.

        Returns
        -------
        `ScrydexHTTP` | `None`
            The session. `None` is what every layer below reads to tell
            a local client from one that can pay for a storage miss.
        """
        return ScrydexHTTP(self.config)

    def _open_storage(self) -> ScrydexStorage:
        """Return the database this client reads and writes.

        Override to open the database another way.

        `storage.enabled=False` is the caller asking for nothing on
        disk. An in-memory connection is opened all the same, because
        every write below this line is unconditional; nothing reaches a
        file, the first retrieval of anything is a request, and a call
        whose whole purpose is the database raises
        `StorageRequiredError`.

        Returns
        -------
        `ScrydexStorage`
            The storage layer, open on the configured path or in memory.

        Notes
        -----
        An in-memory database holds what a sweep walks through it, so a
        catalogue sweep with `storage.enabled=False` costs memory a file
        would not.
        """
        storage = self.config.storage
        return ScrydexStorage(
            storage.resolve_db_path() if storage.enabled else ":memory:",
            max_response_bytes = storage.max_response_bytes,
        )

    @cached_property
    def account(self) -> AccountNamespace:
        """The account behind the API key, and what it has spent.

        Returns
        -------
        `AccountNamespace`
            The same namespace on every call.
        """
        return AccountNamespace(self)

    async def require(self, *features: Feature) -> None:
        """Raise unless the plan reaches every named feature.

        Asking for nothing sends nothing, so a run served entirely from
        storage never touches the network.

        Parameters
        ----------
        *features : `Feature`
            The features the caller needs served. None named is a
            no-op.

        Raises
        ------
        `PlanAccessError`
            If the plan reaches none of one or more named features.
            Raised before any request is sent.
        """
        if not features:
            return

        plan = await self._read_plan()
        missing = tuple(
            str(feature) for feature in features if not plan.has(feature)
        )
        if missing:
            raise PlanAccessError(missing, plan=plan)

    async def _read_plan(self) -> Plan:
        """Return the account's plan, reading it at most once per client.

        The plan is derived from the account's allowance. Reading it is
        also the credential check, the usage endpoint being the one
        request the API serves for free, so it proves the key and the
        team ID before anything billable is sent.

        Returns
        -------
        `Plan`
            The plan, from the config if one was configured there.

        Raises
        ------
        `AuthenticationError`
            If the API rejects the key or the team ID.
        `UnknownPlanError`
            If the allowance read back names no plan the SDK knows.
        """
        if self.plan is not None:
            return self.plan

        usage = await self.account.get_usage()
        if usage.plan is None:
            raise UnknownPlanError(usage.monthly_credits)

        self.plan = usage.plan
        LOG.debug("derived the %s plan from %s", self.plan, USAGE_PATH)
        return self.plan

    # Images

    @cached_property
    def images(self) -> ImageClient:
        """The image downloader and its cache, built on first use.

        Lazy on purpose: a caller who never touches images never creates
        the folder and never opens the second `httpx.AsyncClient`. That
        is also why `close` looks for this in `vars(self)` rather than
        reading the property, which would build the thing it is trying
        to close.

        Images cost no credits and are served from another host, so this
        works on a local client too, where `account.get_usage` and
        `event` raise `LocalOnlyError`.

        Returns
        -------
        `ImageClient`
            The same client on every call, on `config.images`.
        """
        images = self.config.images
        return ImageClient(images)

    # Events

    def event(
        self,
        name: str | EventCallback | None = None,
        *,
        tcg:           TCG | None = None,
        expansion_ids: str | Iterable[str] | None = None,
    ) -> EventCallback | Callable[[EventCallback], EventCallback]:
        """Register a webhook handler, as a decorator.

        Bare -- ``@client.event`` -- takes the event from the function's
        own name. Called -- ``@client.event("on_price_update")`` -- lets
        the function be named anything, and is the form that carries
        filters. Registering a second handler under one name adds it
        rather than replacing the first, and they run in order.

        Parameters
        ----------
        name : `str` | `EventCallback` | `None`
            The event to handle, or the decorated function when the
            decorator is used bare. Taken from the function's name if
            not given, and must be one of `scrydex.events.EVENT_NAMES`.
        tcg : `TCG` | `None`
            Only receive events for this game. Not accepted on a client
            already scoped to one game. An event belonging to no game
            never matches it. `None` receives every game's.
        expansion_ids : `str` | `Iterable[str]` | `None`
            Only receive events naming at least one of these expansions,
            and receive them narrowed: the handler's
            ``event.expansion_ids`` holds the matching ones and nothing
            else. `None` receives every expansion's.

        Returns
        -------
        `EventCallback` | `Callable[[EventCallback], EventCallback]`
            The handler itself when used bare, and the decorator that
            registers one when called.

        Raises
        ------
        `ValueError`
            If the name is not a Scrydex event, or `tcg` is given on a
            client already scoped to one game.
        `TypeError`
            If the handler is not an ``async def``.
        `LocalOnlyError`
            On a client with no API session, there being no account to
            receive for.

        Examples
        --------
        ```
        @client.event
        async def on_raw_price_update(event: PriceUpdate) -> None:
            ...

        @client.event("on_pop_report_update", expansion_ids=["base1"])
        async def watched(event: PopulationUpdate) -> None:
            ...
        ```
        """
        self._require_events("event handlers")
        return self._events.event(
            name, tcg=tcg, expansion_ids=expansion_ids,
        )

    def parse(self, body: bytes, headers: Mapping[str, str]) -> Event:
        """Return the verified event a delivery describes.

        For a caller who already runs a web server: verify and parse
        here, then hand the result to `dispatch`. `run` does both.

        Parameters
        ----------
        body : `bytes`
            The raw request body. The signature is over the exact bytes
            that arrived, so JSON that has been decoded and re-encoded
            will not verify.
        headers : `Mapping[str, str]`
            The request headers. Looked up case-insensitively.

        Returns
        -------
        `Event`
            The parsed event.

        Raises
        ------
        `WebhookSignatureError`
            If the delivery cannot be proved to come from Scrydex.
            Answer ``401``.
        `WebhookError`
            If the body is not a valid event payload. Answer ``400``.
        `ConfigError`
            If no `webhook_secret` is configured.
        `LocalOnlyError`
            On a client with no API session.
        """
        return self._webhooks().parse(body, headers)

    async def dispatch(self, event: Event) -> None:
        """Mark what the event invalidated stale, then run its handlers.

        The stale-marking comes first and costs nothing: an event says
        which expansions changed, so what is stored for them is cleared
        before any handler reads it. A handler that then calls `get_card`
        gets fresh data. Nothing here buys anything.

        Handlers run most specific first, each at most once, and one
        that raises is logged with the event's ID while the rest still
        run.

        Parameters
        ----------
        event : `Event`
            The event to act on.

        Raises
        ------
        `LocalOnlyError`
            On a client with no API session, which registers no handlers
            to run.
        """
        self._require_events("event dispatch")
        await self._mark_stale(event)
        await self._events.dispatch(event)

    async def _mark_stale(self, event: Event) -> None:
        """Clear the stored data this event invalidated, for free.

        Only the field the event names is cleared, so the rest of each
        card stays bought. A delivery for a game this client does not
        serve clears nothing.

        Parameters
        ----------
        event : `Event`
            The event whose expansions and field to clear.
        """
        expansion_ids = getattr(event, "expansion_ids", None)
        if not expansion_ids or event.tcg is None:
            return

        includes = STALE_INCLUDES.get(event.handlers()[0])
        if includes is None:
            return

        namespace = self._namespace_map().get(event.tcg)
        if namespace is None:
            LOG.debug("%s is not served by this client", event.tcg)
            return

        # Both halves: the row bits are what a single-card read filters
        # on, and the coverage flags are what a collection read asks
        # instead of counting rows.
        async with self._storage.transaction():
            cleared = await namespace._cards.mark_stale(  # naming: ignore[VIS013]
                expansion_ids, **includes,
            )
            await self._storage.coverage.mark_stale(
                event.tcg,
                expansion_ids,
                features=tuple(Feature(name) for name in includes),
            )

        package = event.tcg.package
        LOG.debug(
            "marked %s stale on %d %s card(s)",
            ", ".join(includes),
            cleared,
            package,
        )

    def _namespace_map(self) -> dict[TCG, Namespace]:
        """Return every namespace this client serves, keyed by game.

        Read off the instance rather than declared, so a client that
        gains a namespace needs nothing here.
        """
        found: dict[TCG, Namespace] = {}
        if isinstance(self, Namespace):
            found[self.GAME] = self
        for value in vars(self).values():
            if isinstance(value, Namespace):
                found[value.GAME] = value
        return found

    def _webhooks(self) -> WebhookReceiver:
        """Return the webhook receiver, built on first use.

        Built on first use rather than in the constructor because it
        needs the webhook secret.

        Returns
        -------
        `WebhookReceiver`
            The receiver, the same one on every call.

        Raises
        ------
        `ConfigError`
            If the configuration carries no `webhook` section, or that
            section carries no secret.
        `LocalOnlyError`
            On a client with no API session.
        """
        self._require_events("webhooks")

        if self._receiver is None:
            webhook = self.config.webhook
            if webhook is None or webhook.secret is None:
                raise ConfigError(
                    "a webhook section with a secret is required to "
                    "receive events: pass webhook={\"secret\": ...} to "
                    "ScrydexConfig or set SCRYDEX_WEBHOOK_SECRET in the "
                    "environment or a local .env file",
                )
            self._receiver = WebhookReceiver(
                webhook.secret.get_secret_value(),
                webhook.path,
                self.dispatch,
            )

        return self._receiver

    def _require_events(self, asked: str) -> None:
        """Raise on a client with no API session.

        Parameters
        ----------
        asked : `str`
            The name of the call being made, quoted in the error.

        Raises
        ------
        `LocalOnlyError`
            If the client has no API session, there being no account to
            receive events for.
        """
        if self._http is None:
            raise LocalOnlyError(asked)

    # Lifecycle

    async def start(self) -> None:
        """Start the client and serve webhooks until cancelled.

        Reads the plan, which proves the API key and the team ID, binds
        the receiver, dispatches `on_ready`, and then blocks. Use this
        inside an event loop that is already running; `run` is the same
        thing for a script that owns the process.

        Returns only when the task running it is cancelled. The client
        is closed on the way out either way.

        Raises
        ------
        `AuthenticationError`
            If the API rejects the key or the team ID.
        `ConfigError`
            If the configuration carries no `webhook` section, or that
            section carries no secret.
        `LocalOnlyError`
            On a client with no API session.
        """
        receiver = self._webhooks()
        # `_webhooks` raised unless a section with a secret is there.
        webhook = self.config.webhook
        assert webhook is not None

        try:
            await self._read_plan()

            if not len(self._events):
                # The likeliest reason nothing ever appears to happen,
                # and free to report now.
                LOG.warning(
                    "no event handlers are registered, so deliveries will "
                    "be verified and then discarded",
                )

            await self._events.dispatch(ReadyEvent(id="ready", name="ready"))
            await receiver.serve(webhook.host, webhook.port)
        finally:
            await self.close()

    def run(
        self,
        *,
        log_level:   int | str | None = None,
        log_handler: logging.Handler | None = None,
        root_logger: bool = False,
    ) -> None:
        """Configure logging, start the client, and block until stopped.

        The entry point for a script whose whole job is receiving events.
        It owns the event loop, so it cannot be called from inside one;
        ``await start()`` is the call for that. Ctrl+C stops it, and is
        not an error.

        This is the one call in the SDK that configures logging, an
        application's entry point being the one place that may.

        Parameters
        ----------
        log_level : `int` | `str` | `None`
            A `logging` constant or level name. Defaults to
            `logging.INFO`.
        log_handler : `logging.Handler` | `None`
            Replaces the default stderr handler. `None` keeps it.
        root_logger : `bool`
            Format every library's records, not only this SDK's.
            Defaults to `False`.

        Raises
        ------
        `RuntimeError`
            If an event loop is already running in this thread.
        `ConfigError`
            If no `webhook_secret` is configured.
        `LocalOnlyError`
            On a client with no API session.
        """
        setup_logging(
            logging.INFO if log_level is None else log_level,
            handler     = log_handler,
            root_logger = root_logger,
        )

        try:
            asyncio.run(self.start())
        except KeyboardInterrupt:
            # Ctrl+C is how this is meant to end. `start` closed the
            # client in its own `finally` before the interrupt got here.
            LOG.info("stopped")

    async def close(self) -> None:
        """Close the API session, the image session and the database.

        Does nothing on a client that is already closed.
        """
        if self._closed:
            return
        self._closed = True
        if self._http is not None:
            await self._http.aclose()
        # Read off the instance, not through the property: a client that
        # never asked for an image has nothing here to close, and
        # touching `self.images` would build one to close it.
        images = vars(self).get("images")
        if images is not None:
            await images.aclose()
        await self._storage.close()

    async def __aenter__(self) -> Self:
        """Read the plan, and close the client again if that fails.

        Reading the plan proves the credentials, so a run that could not
        be gated never begins.
        """
        # The context was never entered if this raises, so `__aexit__`
        # will not run and the connections are closed here.
        try:
            await self._read_plan()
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


class TCGClient(BaseClient, Namespace[Any, Any, Any]):
    """One namespace's surface on its own runtime.

    A subclass pairs this with the namespace it serves --
    ``class MTGClient(TCGClient, MTGNamespace)`` -- and names it as
    `NAMESPACE_BASE`. `BaseClient` owns the config, session and
    storage, and the namespace owns the calls, so every method the
    namespace gains arrives here with it.

    `Scrydex().mtg` is the same namespace class, bound to a runtime it
    shares with five other namespaces.
    """

    NAMESPACE_BASE: ClassVar[type[Namespace]]
    """The namespace half of this client, built second.

    Named rather than found: the two `__init__` signatures differ, so
    neither half can call the other cooperatively, and reading the
    namespace off this class's own MRO would pick `BaseClient`.
    """

    def __init__(self, config: ScrydexConfig | None = None) -> None:
        # The runtime first, because the namespace is built against it:
        # it reads `_storage` and `config` in its own `__init__`.
        BaseClient.__init__(self, config)
        self.NAMESPACE_BASE.__init__(self, self)


if TYPE_CHECKING:
    def is_a_namespace_host(client: BaseClient) -> NamespaceHost:
        """Fail type checking unless `BaseClient` is a `NamespaceHost`.

        Checked rather than declared: inheriting the protocol would put
        its members on every client as defaults, and the point is that
        the client already has them.
        """
        return client
