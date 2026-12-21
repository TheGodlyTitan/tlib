"""Holds what a declaration needs at call time, and the two mode bases.

A declaration -- a `Namespace`, a `Resource`, an operation -- carries no
transport and no credentials. It is mounted onto a client, and the client
hands it a `Runtime`: the one object every call reads to find out where
to send a request and how to decode the answer.

Mounting is what makes the same declaration reusable. Binding is what
makes it concrete: `bills.bind(congress=119)` returns a copy holding that
value, makes no request, and leaves the original untouched.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from dataclasses import dataclass, field

from .errors import ConfigurationError, DefinitionError
from .paths import PathTemplate
from .auth import same_origin

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any

    from .adapters import ResponseAdapter
    from .errors import HTTPStatusError
    from .response import Response
    from .cache import AsyncCache, Cache
    from .auth import Auth


__all__ = (
    "ResponseObserver",
    "AsyncComponent",
    "SyncComponent",
    "BaseComponent",
    "Runtime",
)


type ResponseObserver = Callable[[Response], None]
"""Reads one response and returns nothing.

Observes rather than intercepts: it cannot replace a response, retry a
request, or stop one being judged. Those want the middleware pipeline
``ISSUES.md`` issue 8 describes, and keeping this hook observe-only is
what makes it safe to ship before that exists.

Called synchronously in both execution modes, so an observer must not
block or await. One that needs to do I/O queues the work instead.
"""


@dataclass(frozen=True, slots=True)
class Runtime:
    """Everything a mounted declaration needs to execute one call.

    Built by a client and passed down the mount tree unchanged, so a
    nested resource shares its client's transport, credentials and
    adapter without knowing which client it belongs to.

    Attributes
    ----------
    transport : `Any`
        The transport to send through. Typed loosely because one runtime
        serves both execution modes; the client has already verified it
        matches.
    base_url : `str`
        The scheme and host, with no trailing slash. Path templates are
        appended to it.
    query_params : `tuple[tuple[str, str], ...]`
        Client-level query parameters added to every request, such as
        Congress.gov's ``format=json``.
    cache : `Cache` | `AsyncCache` | `None`
        The response cache, where one is configured. `None` sends every
        request to the transport.
    on_response : `Callable[[Response], None]` | `None`
        Called with every response the transport returns, before the
        status is judged, so a rejected one is seen too. `None` observes
        nothing.
    errors : `Mapping[int, type[HTTPStatusError]]`
        The client's own status overrides, in force for every component
        beneath it. A component's or an operation's own map wins over
        this one.
    """

    transport:    Any
    base_url:     str
    adapter:      ResponseAdapter
    auth:         Auth | None                  = None
    headers:      Mapping[str, str]            = field(default_factory=dict)
    query_params: tuple[tuple[str, str], ...]  = ()
    timeout:      float | None                 = None
    cache:        Cache | AsyncCache | None    = None
    on_response:  ResponseObserver | None      = None
    errors:       Mapping[int, type[HTTPStatusError]] = field(
        default_factory = dict,
    )

    def url_for(self, path: str) -> str:
        """Return the absolute URL for one already-rendered path.

        A path that is already absolute is returned unchanged, so a URL
        an API supplied in a response body -- a pagination link, a
        redirect target -- can be sent without being concatenated onto
        the host a second time.
        """
        if path.startswith(("http://", "https://")):
            return path
        return f"{self.base_url}{path}"

    def is_own_origin(self, url: str) -> bool:
        """Return whether `url` shares an origin with this client's host.

        Credentials go only to the host the client was configured for. A
        URL read out of a response body is data, not configuration, so it
        is checked before anything is attached to it.
        """
        return same_origin(url, self.base_url)


class BaseComponent:
    """Shared declaration state for a namespace or a resource.

    A subclass declares its path, its default model, its error map and
    whether its operations need credentials. Instances of it are created
    by the mount descriptor, never by an SDK directly.

    Attributes
    ----------
    PATH : `ClassVar[str]`
        This component's path relative to whatever it is mounted on.
    MODEL : `ClassVar[Any]`
        The response model its operations use when they declare none of
        their own. `None` leaves every operation to declare its own.
    ERRORS : `ClassVar[Mapping[int, type[HTTPStatusError]]]`
        Status-to-exception overrides applying to every operation
        beneath this component.
    AUTH : `ClassVar[bool | None]`
        Whether operations here send credentials. `None` inherits from
        the parent, which is what a component declaring nothing does.
    """

    PATH:   ClassVar[str]                                 = "/"
    MODEL:  ClassVar[Any]                                 = None
    ERRORS: ClassVar[Mapping[int, type[HTTPStatusError]]] = {}
    AUTH:   ClassVar[bool | None]                         = None

    def __init__(
        self,
        runtime: Runtime | None              = None,
        prefix:  PathTemplate | None         = None,
        bound:   Mapping[str, object] | None = None,
    ) -> None:
        self.runtime = runtime
        self.prefix  = prefix if prefix is not None else PathTemplate.parse("/")
        self.bound: dict[str, object] = dict(bound or {})

    # ── Declaration ──────────────────────────────────────────────────────────

    @classmethod
    def path_template(cls) -> PathTemplate:
        """Return this component's own declared path, parsed."""
        return PathTemplate.parse(cls.PATH)

    @property
    def unbound(self) -> frozenset[str]:
        """Return the placeholder names still needing a value."""
        declared = self.prefix.params
        return frozenset(declared) - frozenset(self.bound)

    @property
    def is_ready(self) -> bool:
        """Return whether every placeholder in the mount path has a value.

        An operation of its own may still supply the rest, so a component
        that is not ready is not necessarily unusable.
        """
        return not self.unbound

    # ── Binding ──────────────────────────────────────────────────────────────

    def bind[SelfT: BaseComponent](self: SelfT, **params: object) -> SelfT:
        """Return a copy of this component with `params` fixed.

        Makes no request and does not mutate the receiver, so one bound
        context can be reused and several can coexist.

        Raises
        ------
        `DefinitionError`
            If a name is not a placeholder anywhere in this component's
            mount path.
        """
        accepted = self.prefix.params
        unknown  = sorted(set(params) - set(accepted))
        if unknown:
            listed   = ", ".join(unknown)
            declared = ", ".join(sorted(accepted)) or "none"
            raise DefinitionError(
                f"{type(self).__name__} has no path parameter(s) {listed}; "
                f"it declares: {declared}",
            )

        clone        = type(self)(self.runtime, self.prefix, self.bound)
        clone.bound |= params
        return clone

    # ── Runtime ──────────────────────────────────────────────────────────────

    def attach(
        self,
        runtime: Runtime,
        prefix:  PathTemplate,
        bound:   Mapping[str, object],
    ) -> None:
        """Give this component the runtime and mount context of its parent.

        Called by the mount descriptor. An SDK never calls it.
        """
        self.runtime = runtime
        self.prefix  = prefix
        self.bound   = dict(bound)

    def require_runtime(self) -> Runtime:
        """Return this component's runtime.

        Raises
        ------
        `ConfigurationError`
            If the component was constructed outside a client, which
            leaves it with no transport to send through.
        """
        if self.runtime is None:
            raise ConfigurationError(
                f"{type(self).__name__} is not mounted on a client; declare "
                f"it with @namespace or @resource rather than constructing "
                f"it directly",
            )
        return self.runtime

    def error_map(self) -> dict[int, type[HTTPStatusError]]:
        """Return the status overrides in force for this component.

        Walks the MRO from the base down, so a subclass override wins
        over the class it inherited from.
        """
        merged: dict[int, type[HTTPStatusError]] = {}
        for klass in reversed(type(self).__mro__):
            declared = klass.__dict__.get("ERRORS")
            if declared:
                merged.update(declared)
        return merged

    def __repr__(self) -> str:
        state = "ready" if self.is_ready else f"unbound={sorted(self.unbound)}"
        return f"<{type(self).__name__} {self.prefix.template} {state}>"


class SyncComponent(BaseComponent):
    """A component whose operations block until a response arrives."""


class AsyncComponent(BaseComponent):
    """A component whose operations are awaited."""
