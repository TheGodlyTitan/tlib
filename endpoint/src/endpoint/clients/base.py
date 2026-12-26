from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from inspect import iscoroutinefunction
import asyncio

from endpoint.errors import (
    RequestValidationError,
    ConfigurationError,
    check_errors,
)
from endpoint.messages import (
    hide_credentials,
    encode_params,
    merge_headers,
    fill_address,
    PathTemplate,
    bare_media,
)
from endpoint.adapters import StdlibAdapter
from endpoint.codecs import DEFAULT_CODECS
from endpoint.transports import sends_coroutine
from endpoint.engine import (
    direct_call,
    Renewal,
    Runtime,
)
from endpoint.binding import declared_params

from .checks import (
    check_observer,
    check_methods,
    check_adapter,
    check_seconds,
    check_auth,
    check_host,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from typing import Any
    from endpoint.errors import (
        HTTPStatusError,
        ErrorRule,
    )
    from endpoint.messages import RequestOptions
    from endpoint.adapters import ResponseAdapter
    from endpoint.auth import Auth
    from endpoint.cache import (
        AsyncCache,
        Cache,
    )
    from endpoint.codecs import Codec
    from endpoint.retry import RetryPolicy
    from endpoint.engine import (
        ResponseObserver,
        AttemptObserver,
        RequestObserver,
        BeforeSend,
        Call,
    )


__all__ = (
    "CLIENT_NAMES",
    "BaseClient",
)


class BaseClient:
    """Shared configuration and lifetime for both client modes.

    `HEADERS`, `QUERY_PARAMS`, `CODECS` and `ERRORS` add to what a parent
    class declares, and replace only the entries they name.

    Attributes
    ----------
    HOST : `ClassVar[str | None]`
        The scheme and host every request goes to, optionally with a
        path prefix. A subclass sets it, or the caller passes `host`.
    QUERY_PARAMS : `ClassVar[Mapping[str, str]]`
        Query parameters added to every request Endpoint addresses. A URL
        an API gave, such as a next link, is sent as written.
    HEADERS : `ClassVar[Mapping[str, str]]`
        Headers added to every request this client sends.
    ERRORS : `ClassVar[Mapping[int, ErrorRule]]`
        Status-to-exception overrides for every operation under this
        client. An API answering an authentication failure with 403
        rather than 401 is corrected once here, instead of on every
        component.
    ERROR_BASE : `ClassVar[type[HTTPStatusError] | None]`
        The API's own error. Every status failure is an instance of it
        and of the class its status has, so a caller may catch either.
        A class in `ERRORS` that already extends it is raised as is.
    CODECS : `ClassVar[Mapping[str, Codec]]`
        Codecs added to the framework's own, keyed by media type in any
        case. Parameters on a key are ignored.
    MAX_REDIRECTS : `ClassVar[int]`
        Redirects to follow. Zero, the default, raises on a 3xx.
        Credentials are dropped at the first hop to another origin.
    IDEMPOTENCY_HEADER : `ClassVar[str | None]`
        The header this API reads an idempotency key from. Setting it
        sends a generated key with every POST and PATCH that names none,
        which makes them safe to retry.

    Raises
    ------
    `ConfigurationError`
        If a setting could never work: no host or one that is not a URL,
        `ERRORS` keyed by anything but integers, credentials, an adapter, a
        cache, a retry policy or a codec of the wrong kind, a time limit
        that is not positive, a default query parameter with no text form,
        a name in `bound` that no path beneath the client declares, an
        observer or `apply` that would need awaiting, or an async `refresh`
        or `before_send` on a blocking client.
    """

    HOST:         ClassVar[str | None]                    = None
    QUERY_PARAMS: ClassVar[Mapping[str, str]]             = {}
    HEADERS:      ClassVar[Mapping[str, str]]             = {}
    ADAPTER:      ClassVar[type[ResponseAdapter] | None]   = None
    ERRORS:       ClassVar[Mapping[int, ErrorRule]]        = {}
    ERROR_BASE:   ClassVar[type[HTTPStatusError] | None]   = None
    CODECS:       ClassVar[Mapping[str, Codec]]            = {}

    MAX_REDIRECTS:      ClassVar[int]        = 0
    IDEMPOTENCY_HEADER: ClassVar[str | None] = None

    def __init__(
        self,
        host:        str | None                   = None,
        auth:        Auth | None                  = None,
        adapter:     ResponseAdapter | None       = None,
        transport:   Any                          = None,
        headers:     Mapping[str, str] | None     = None,
        params:      Mapping[str, str] | None     = None,
        timeout:     float | None                 = None,
        cache:       Cache | AsyncCache | None    = None,
        bound:       Mapping[str, object] | None  = None,
        on_response: ResponseObserver | None      = None,
        on_request:  RequestObserver | None       = None,
        retry:       RetryPolicy | None           = None,
        deadline:    float | None                 = None,
        on_attempt:  AttemptObserver | None       = None,
        before_send: BeforeSend | None            = None,
    ) -> None:
        resolved = host if host is not None else type(self).HOST
        if not resolved:
            raise ConfigurationError(
                f"{type(self).__name__} has no host; set HOST on the class "
                f"or pass host= to the constructor",
            )

        # Checked before a transport is made, which would be left open.
        host    = check_host(resolved)
        errors  = self.error_map()
        adapter = adapter if adapter is not None else self.default_adapter()
        check_errors(errors)
        check_auth(auth)
        check_adapter(adapter)
        check_observer("on_request", on_request)
        check_observer("on_response", on_response)
        check_observer("on_attempt", on_attempt)
        timeout  = check_seconds("timeout", timeout)
        deadline = check_seconds("deadline", deadline)
        check_bound(type(self), bound or {})
        if retry is not None:
            check_methods("retry=", retry, "next_delay", "should_retry_error")
            # Read after every accepted response.
            if not hasattr(retry, "budget"):
                raise ConfigurationError(
                    f"retry= was given {type(retry).__name__}, which has no "
                    f"budget; subclass RetryPolicy, or set budget = None",
                )
        cache = self.check_cache(cache)
        if cache is not None:
            check_methods("cache=", cache, "get", "set")

        # Within one class, a bare key wins over one with parameters, and
        # one with no padding wins over one with it.
        codecs = {
            bare_media(media): codec
            for mapping in inherited_maps(type(self), "CODECS")
            for media, codec in sorted(
                mapping.items(),
                key=lambda item: (
                    ";" not in str(item[0]),
                    str(item[0]).lower() == bare_media(item[0]),
                ),
            )
        }
        for media, codec in codecs.items():
            if codec is None:  # None switches a built-in codec off.
                continue
            # One direction is enough: a response may never be sent back.
            # Text and bytes have one of the two, and are no codec.
            ways = ("decode", "encode")
            used = [
                way for way in ways
                if callable(getattr(codec, way, None))
                and not isinstance(codec, (str, bytes, bytearray))
            ]
            check_methods(f"CODECS[{media!r}]", codec, *(used or ways))

        kind     = type(self)
        defaults = {**merge_declared(kind, "QUERY_PARAMS"), **(params or {})}
        try:
            query_params = tuple(encode_params(defaults))
        except RequestValidationError as exc:
            raise ConfigurationError(f"params= or QUERY_PARAMS: {exc}") from exc

        chosen = transport if transport is not None else (
            self.default_transport()
        )
        declared: dict[str, str] = {}
        for each in inherited_maps(kind, "HEADERS"):
            declared = merge_headers(declared, each)

        self.host      = host
        self.closed    = False
        self.transport = self.check_transport(chosen)
        self.bound: dict[str, object] = dict(bound or {})

        lock = asyncio.Lock() if sends_coroutine(self.transport) else None
        check_observer("before_send", before_send, may_await=lock is not None)
        if lock is None and iscoroutinefunction(getattr(auth, "refresh", None)):
            raise ConfigurationError(
                f"{type(auth).__name__}.refresh() is a coroutine function, "
                f"which a blocking client cannot await",
            )

        self.runtime = Runtime(
            transport          = self.transport,
            base_url           = self.host,
            adapter            = adapter,
            auth               = auth,
            headers            = merge_headers(declared, headers or {}),
            query_params       = query_params,
            timeout            = timeout,
            cache              = cache,
            on_response        = on_response,
            on_request         = on_request,
            on_attempt         = on_attempt,
            before_send        = before_send,
            errors             = errors,
            error_base         = type(self).ERROR_BASE,
            retry              = retry,
            deadline           = deadline,
            codecs             = {**DEFAULT_CODECS, **codecs},
            max_redirects      = type(self).MAX_REDIRECTS,
            idempotency_header = type(self).IDEMPOTENCY_HEADER,
            error_message      = self.error_message,
            renewal            = Renewal(lock),
        )

    # ── Subclass Hooks ───────────────────────────────────────────────────────

    def default_adapter(self) -> ResponseAdapter:
        """Return the adapter to use when the caller supplied none.

        Instantiates `ADAPTER` where a subclass declares one, so an SDK
        names its model library once on the class rather than at every
        call site. Falls back to `StdlibAdapter`, which builds what the
        standard library can and depends on nothing.
        """
        declared = type(self).ADAPTER
        if declared is not None:
            if not callable(declared):
                raise ConfigurationError(
                    f"{type(self).__name__}.ADAPTER takes a class, such as "
                    f"StdlibAdapter; pass an instance as adapter=",
                )
            return declared()
        return StdlibAdapter()

    def error_map(self) -> dict[int, ErrorRule]:
        """Return this client's status overrides, merged down the MRO.

        A subclass's `ERRORS` wins over the class it inherited from, so
        one client may extend another's map rather than replacing it.
        """
        return merge_declared(type(self), "ERRORS")

    @staticmethod
    def error_message(body: Any) -> str | None:
        """Return the API's explanation from one decoded error body.

        Override to say where this API puts it. The text is added to the
        exception's own and kept as its `detail`. Raising, or returning
        anything but text, counts as finding none.

        Examples
        --------
        .. code-block:: python

            @staticmethod
            def error_message(body: Any) -> str | None:
                message: str = body["error"]["message"]
                return message
        """
        return None

    def default_transport(self) -> Any:
        """Return the transport to use when the caller supplied none.

        Override to change the default for one SDK.
        """
        raise NotImplementedError

    def check_transport(self, transport: Any) -> Any:
        """Return `transport` if it matches this client's execution mode.

        Override is not expected; each mode supplies its own.
        """
        raise NotImplementedError

    def check_cache(
        self,
        cache: Cache | AsyncCache | None,
    ) -> Cache | AsyncCache | None:
        """Return `cache` if this client's execution mode can use it."""
        return cache

    # ── Runtime ──────────────────────────────────────────────────────────────

    def require_runtime(self) -> Runtime:
        """Return this client's runtime.

        Raises
        ------
        `ConfigurationError`
            If the client has been closed, since its transport can no
            longer send.
        """
        if self.closed:
            raise ConfigurationError(
                f"{type(self).__name__} is closed; build a new client rather "
                f"than reusing a closed one",
            )
        return self.runtime

    def url_for(self, path: str, values: Mapping[str, object]) -> str:
        """Return the absolute URL of one path, or a complete URL filled in.

        Only what comes before the query or fragment is filled in.

        Raises
        ------
        `DefinitionError`
            If that part of `path` has a malformed or repeated placeholder.
            Also if `path` is relative and has one in its query or fragment.
        `RequestValidationError`
            If `values` names no placeholder of that part, a placeholder has
            no value, or a value cannot be written in a path.
        `ConfigurationError`
            If the client has been closed.
        """
        runtime = self.require_runtime()
        root    = PathTemplate.parse("/")
        return runtime.url_for(fill_address(root, path, self.bound, values))

    def _direct_call(
        self,
        method:      str,
        path:        str,
        response:    Any,
        path_params: Mapping[str, object] | None,
        params:      Mapping[str, object] | None,
        headers:     Mapping[str, str | None] | None,
        body:        object,
        media_type:  str,
        options:     RequestOptions | None,
    ) -> tuple[Runtime, Call]:
        """Return what sends one undeclared request."""
        runtime = self.require_runtime()
        url     = self.url_for(path, path_params or {})
        return runtime, direct_call(
            runtime, method, url, response, params, headers, body, media_type,
            options, True,
        )

    def __repr__(self) -> str:
        state = "closed" if self.closed else "open"
        host  = hide_credentials(self.host)
        return f"<{type(self).__name__} {host} {state}>"


CLIENT_NAMES: frozenset[str] = frozenset({
    *(name for name in dir(BaseClient) if not name.startswith("__")),
    "transport", "runtime", "closed", "bound", "close", "host",
    "request", "follow",
})
"""Names no mount may take: what a client holds, and what closes it."""


# Functions rather than methods, whose names a client's mounts would lose.

def check_bound(kind: type[BaseClient], bound: Mapping[str, object]) -> None:
    """Raise if a bound value fills no path beneath a client.

    Resolves every mount, so it is skipped where nothing is bound.

    Raises
    ------
    `ConfigurationError`
        If a name is declared nowhere.
    """
    if not bound:
        return
    declared = declared_params(kind)
    unknown  = sorted(bound.keys() - declared)
    if unknown:
        listed = ", ".join(unknown)
        known  = ", ".join(sorted(declared)) or "none"
        raise ConfigurationError(
            f"bound= names {listed}, which no path of {kind.__name__} has; "
            f"it declares: {known}",
        )


def inherited_maps(
    kind: type[BaseClient],
    name: str,
) -> Iterator[Mapping[Any, Any]]:
    """Yield the mapping each class of `kind` declares, base first."""
    for klass in reversed(kind.__mro__):
        yield vars(klass).get(name) or {}


def merge_declared(kind: type[BaseClient], name: str) -> dict[Any, Any]:
    """Return those mappings as one, a subclass's entries winning."""
    return {
        key: value
        for declared in inherited_maps(kind, name)
        for key, value in declared.items()
    }
