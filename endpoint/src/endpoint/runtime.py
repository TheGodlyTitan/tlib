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
from typing import TYPE_CHECKING, ClassVar, cast
from dataclasses import dataclass, replace, field

from .errors import (
    ConfigurationError,
    DefinitionError,
)
from .params import (
    encode_query,
    JSON_MEDIA,
    QueryStyle,
)
from .auth import same_origin
from .codecs import DEFAULT_CODECS
from .request import OpMethod
from .paths import (
    encode_segment,
    PathTemplate,
)
from .pipeline import (
    decode_result,
    check_fixed,
    build_call,
    is_stream,
)
from .execution import (
    run_async,
    run_sync,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from .errors import ErrorRule
    from .adapters import ResponseAdapter
    from .auth import Auth
    from .cache import (
        AsyncCache,
        Cache,
    )
    from .codecs import Codec
    from .retry import RetryPolicy
    from .execution import Call
    from .request import (
        RequestOptions,
        Request,
    )
    from .pipeline import RequestPlan
    from .response import Response


__all__ = (
    "ResponseObserver",
    "RequestObserver",
    "AsyncComponent",
    "BaseComponent",
    "SyncComponent",
    "Declaration",
    "direct_call",
    "follow_call",
    "Runtime",
)


type ResponseObserver = Callable[[Response], None]
"""Reads one response and returns nothing.

Observes rather than intercepts: it cannot replace a response, retry a
request, or stop one being judged.

Called synchronously in both execution modes, so an observer must not
block or await. One that needs to do I/O queues the work instead.
"""


type RequestObserver = Callable[[Request], None]
"""Reads one request about to be sent, before credentials are applied.

Raising from it refuses the request, which is how a spending cap is
enforced. Called once per attempt and once per redirect hop.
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
        Where GET responses carrying an ``ETag`` are kept for
        revalidation. `None` keeps nothing.
    on_response : `Callable[[Response], None]` | `None`
        Called with every response the transport returns, before the
        status is judged, so a rejected one is seen too. `None` observes
        nothing.
    errors : `Mapping[int, ErrorRule]`
        The client's own status overrides, in force for every component
        beneath it. A component's or an operation's own map wins over
        this one.
    on_request : `RequestObserver` | `None`
        Called with every request before it is signed and sent. Raising
        refuses it.
    retry : `RetryPolicy` | `None`
        When to repeat a failed attempt. `None` never does.
    deadline : `float` | `None`
        Seconds a whole call may take, retries included.
    max_redirects : `int`
        Redirects one attempt follows. Zero returns the 3xx itself.
    idempotency_header : `str` | `None`
        The header carrying an idempotency key. `None` where the API
        reads none.
    codecs : `Mapping[str, Codec]`
        The codec per media type, for a body that is not JSON.
    plans : `dict[Any, RequestPlan]`
        Plans already resolved for this client, filled as operations are
        first called. Kept here so two clients never share one.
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
    errors:       Mapping[int, ErrorRule]      = field(default_factory=dict)
    on_request:   RequestObserver | None       = None
    retry:        RetryPolicy | None           = None
    deadline:     float | None                 = None
    max_redirects:      int                    = 0
    idempotency_header: str | None             = None
    codecs:       Mapping[str, Codec]          = field(
        default_factory = lambda: DEFAULT_CODECS,
    )
    plans:        dict[Any, RequestPlan]       = field(
        default_factory = dict,
        repr            = False,
        compare         = False,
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


def direct_call(
    runtime:  Runtime,
    method:   str,
    url:      str,
    response: Any,
    params:   Mapping[str, object] | None,
    headers:  Mapping[str, str] | None,
    body:     object,
    media:    str,
    options:  RequestOptions | None,
    signed:   bool,
) -> Call:
    """Return the call one imperative request makes.

    Parameters
    ----------
    params
        Query parameters. A `None` value is omitted.
    signed
        Whether to send credentials where the URL is the client's own.
        A URL pointing elsewhere is never signed, and its query is left
        alone, since either would break or leak through a signed URL.
    """
    query = [
        pair for name, value in (params or {}).items() if value is not None
        for pair in encode_query(name, value, QueryStyle.REPEAT)
    ]
    is_own = runtime.is_own_origin(url)
    call   = build_call(
        runtime,
        str(method),
        url,
        query     = query,
        headers   = headers or {},
        body      = body,
        media     = media,
        options   = options,
        signed    = signed and is_own,
        is_stream = is_stream(response),
        defaults  = is_own,
    )
    return call if is_own else call.without_credentials()


def follow_call(runtime: Runtime, url: str, response: Any) -> Call:
    """Return the GET for one URL an API supplied.

    The URL is sent as given: its query is neither reordered nor added
    to, so a signed or filtered link survives intact. Credentials are
    attached only when it is on the client's own origin, because a
    response body is data and may name any host it likes.
    """
    is_own = runtime.is_own_origin(url)
    call   = build_call(
        runtime,
        OpMethod.GET,
        url,
        signed    = is_own,
        is_stream = is_stream(response),
        defaults  = False,
    )
    return call if is_own else call.without_credentials()


class Declaration:
    """Something declared on a component that may name path parameters."""

    def placeholders(self, seen: frozenset[type]) -> frozenset[str]:
        """Return every path parameter reachable through this one.

        Parameters
        ----------
        seen
            Component classes already being read, so one that mounts
            itself does not recurse.
        """
        raise NotImplementedError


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
    ERRORS : `ClassVar[Mapping[int, ErrorRule]]`
        Status-to-exception overrides applying to every operation
        beneath this component, those of mounted children included.
    AUTH : `ClassVar[bool | None]`
        Whether operations here send credentials. `None` inherits from
        the parent, which is what a component declaring nothing does.
    HOST : `ClassVar[str | None]`
        The host this component and its children are served from, where
        an API splits itself over several. `None` inherits. Credentials
        are sent to it, since the SDK named it.
    """

    PATH:   ClassVar[str]                     = "/"
    MODEL:  ClassVar[Any]                     = None
    ERRORS: ClassVar[Mapping[int, ErrorRule]] = {}
    AUTH:   ClassVar[bool | None]             = None
    HOST:   ClassVar[str | None]              = None

    def __init__(
        self,
        runtime: Runtime | None                          = None,
        prefix:  PathTemplate | None                     = None,
        bound:   Mapping[str, object] | None             = None,
        fixed:   frozenset[str]                          = frozenset(),
        lineage: tuple[type[BaseComponent], ...] | None  = None,
    ) -> None:
        self.runtime = runtime
        self.prefix  = prefix if prefix is not None else PathTemplate.parse("/")
        self.bound: dict[str, object] = dict(bound or {})
        self.fixed   = fixed
        self.lineage = lineage or (type(self),)

    # ── Declaration ──────────────────────────────────────────────────────────

    @classmethod
    def path_template(cls) -> PathTemplate:
        """Return this component's own declared path, parsed."""
        return PathTemplate.parse(cls.PATH)

    @classmethod
    def declared_params(
        cls,
        seen: frozenset[type] = frozenset(),
    ) -> frozenset[str]:
        """Return path parameters named by operations and mounts here."""
        if cls in seen:
            return frozenset()
        names: set[str] = set()
        for klass in cls.__mro__:
            for value in vars(klass).values():
                if isinstance(value, Declaration):
                    names |= value.placeholders(seen | {cls})
        return frozenset(names)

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
            If a name is a placeholder neither in this component's mount
            path nor in anything declared beneath it, or if it was fixed
            by a mount to a different value.
        """
        accepted = self.prefix.params | type(self).declared_params()
        unknown  = sorted(set(params) - set(accepted))
        if unknown:
            listed   = ", ".join(unknown)
            declared = ", ".join(sorted(accepted)) or "none"
            raise DefinitionError(
                f"{type(self).__name__} has no path parameter(s) {listed}; "
                f"it declares: {declared}",
            )

        for name in self.fixed & set(params):
            if encode_segment(params[name]) != encode_segment(self.bound[name]):
                raise DefinitionError(
                    f"{type(self).__name__}.{name} is fixed to "
                    f"{self.bound[name]!r} by its mount and cannot be bound "
                    f"to {params[name]!r}",
                )

        clone = type(self)(
            self.runtime,
            self.prefix,
            {**self.bound, **params},
            self.fixed,
            self.lineage,
        )
        return clone

    # ── Runtime ──────────────────────────────────────────────────────────────

    def attach(
        self,
        runtime: Runtime,
        prefix:  PathTemplate,
        bound:   Mapping[str, object],
        fixed:   frozenset[str]                  = frozenset(),
        lineage: tuple[type[BaseComponent], ...] = (),
    ) -> None:
        """Give this component the runtime and mount context of its parent.

        Called by the mount descriptor. An SDK never calls it.

        Parameters
        ----------
        fixed
            Names in `bound` a mount set, which nothing may rebind.
        lineage
            The component classes above this one, outermost first.
        """
        self.runtime = runtime
        self.prefix  = prefix
        self.bound   = dict(bound)
        self.fixed   = fixed
        self.lineage = (*lineage, type(self))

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

    def url_for(self, path: str, values: Mapping[str, object]) -> str:
        """Return the absolute URL of one path beneath this component.

        Raises
        ------
        `RequestValidationError`
            If `values` contradicts one a mount fixed.
        """
        runtime = self.require_runtime()
        for name in self.fixed & set(values):
            check_fixed(name, self.bound[name], values[name])

        full = self.prefix.join(PathTemplate.parse(path))
        host = self.declared_host() or runtime.base_url
        return f"{host}{full.render({**self.bound, **values})}"

    def declared_host(self) -> str | None:
        """Return the nearest `HOST` declared in this component's lineage."""
        for klass in reversed(self.lineage):
            if klass.HOST is not None:
                return klass.HOST.rstrip("/")
        return None

    def sends_auth(self) -> bool:
        """Return the nearest `AUTH` in the lineage, True where none is."""
        for klass in reversed(self.lineage):
            if klass.AUTH is not None:
                return klass.AUTH
        return True

    def merged_errors(self) -> dict[int, ErrorRule]:
        """Return the client's error map with each component's over it."""
        merged = dict(self.require_runtime().errors)
        for klass in self.lineage:
            merged.update(klass.error_map())
        return merged

    @classmethod
    def error_map(cls) -> dict[int, ErrorRule]:
        """Return the status overrides this class declares itself.

        Walks the MRO from the base down, so a subclass override wins
        over the class it inherited from.
        """
        merged: dict[int, ErrorRule] = {}
        for klass in reversed(cls.__mro__):
            declared = klass.__dict__.get("ERRORS")
            if declared:
                merged.update(declared)
        return merged

    def __repr__(self) -> str:
        state = "ready" if self.is_ready else f"unbound={sorted(self.unbound)}"
        return f"<{type(self).__name__} {self.prefix.template} {state}>"


class SyncComponent(BaseComponent):
    """A component whose operations block until a response arrives."""

    def request[T](
        self,
        method:      str,
        path:        str,
        response:    type[T],
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str] | None    = None,
        body:        object                      = None,
        media_type:  str                         = JSON_MEDIA,
        options:     RequestOptions | None       = None,
    ) -> T:
        """Send one request no operation declares, beneath this component.

        For a call decided at run time, or an endpoint not yet declared.
        It gets the same credentials, retries, error map and codecs a
        declared operation does.

        Parameters
        ----------
        path
            Relative to this component, with ``{placeholders}``.
        response
            What to decode the body into, as a return annotation would
            name it.
        path_params
            Values for placeholders `bind` has not filled.
        params
            Query parameters. A `None` value is omitted.

        Examples
        --------
        .. code-block:: python

            self.request("GET", "/{id}", Item, {"id": 1})
        """
        runtime = self.require_runtime()
        url     = self.url_for(path, path_params or {})
        host    = self.declared_host()
        scoped  = runtime if host is None else replace(runtime, base_url=host)
        call    = direct_call(
            scoped, method, url, response, params, headers, body, media_type,
            options, self.sends_auth(),
        )
        reply  = run_sync(scoped, call)
        errors = self.merged_errors()
        return cast("T", decode_result(scoped, reply, response, errors))


class AsyncComponent(BaseComponent):
    """A component whose operations are awaited."""

    async def request[T](
        self,
        method:      str,
        path:        str,
        response:    type[T],
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str] | None    = None,
        body:        object                      = None,
        media_type:  str                         = JSON_MEDIA,
        options:     RequestOptions | None       = None,
    ) -> T:
        """Send one request no operation declares, beneath this component.

        For a call decided at run time, or an endpoint not yet declared.
        It gets the same credentials, retries, error map and codecs a
        declared operation does.

        Parameters
        ----------
        path
            Relative to this component, with ``{placeholders}``.
        response
            What to decode the body into, as a return annotation would
            name it.
        path_params
            Values for placeholders `bind` has not filled.
        params
            Query parameters. A `None` value is omitted.

        Examples
        --------
        .. code-block:: python

            await self.request("GET", "/{id}", Item, {"id": 1})
        """
        runtime = self.require_runtime()
        url     = self.url_for(path, path_params or {})
        host    = self.declared_host()
        scoped  = runtime if host is None else replace(runtime, base_url=host)
        call    = direct_call(
            scoped, method, url, response, params, headers, body, media_type,
            options, self.sends_auth(),
        )
        reply  = await run_async(scoped, call)
        errors = self.merged_errors()
        return cast("T", decode_result(scoped, reply, response, errors))
