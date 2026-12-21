"""Holds the two clients an SDK subclasses, and what they own.

A client owns the host, the credentials, the transport, the model
adapter and the lifetime of all of it. It hands every mounted namespace
a `Runtime` carrying those, and does nothing else: it builds no URLs and
decodes no bodies.

An SDK declares its host and mounts on a subclass:

```python
class Minecraft(AsyncClient):
    HOST = "https://api.minecraft.com/v1"

    @namespace()
    def servers(self) -> Servers: ...
```
"""
from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Self, cast
from inspect import iscoroutinefunction

from .errors import ConfigurationError
from .params import JSON_MEDIA
from .adapters import StdlibAdapter
from .codecs import DEFAULT_CODECS
from .transport import (
    AsyncHTTPXTransport,
    HTTPXTransport,
    require_async,
    require_sync,
)
from .paths import PathTemplate
from .runtime import (
    direct_call,
    follow_call,
    Runtime,
)
from .pipeline import decode_result
from .execution import (
    run_async,
    run_sync,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import TracebackType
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
    from .runtime import (
        ResponseObserver,
        RequestObserver,
    )
    from .request import RequestOptions


__all__ = (
    "AsyncClient",
    "BaseClient",
    "Client",
)


class BaseClient:
    """Shared configuration and lifetime for both client modes.

    Attributes
    ----------
    HOST : `ClassVar[str | None]`
        The scheme and host every request goes to, optionally with a
        path prefix. A subclass sets it, or the caller passes `host`.
    QUERY_PARAMS : `ClassVar[Mapping[str, str]]`
        Query parameters added to every request this client sends.
    HEADERS : `ClassVar[Mapping[str, str]]`
        Headers added to every request this client sends.
    ERRORS : `ClassVar[Mapping[int, ErrorRule]]`
        Status-to-exception overrides for every operation under this
        client. An API answering an authentication failure with 403
        rather than 401 is corrected once here, instead of on every
        namespace.
    CODECS : `ClassVar[Mapping[str, Codec]]`
        Codecs added to the framework's own, keyed by media type.
    MAX_REDIRECTS : `ClassVar[int]`
        Redirects to follow. Zero, the default, raises on a 3xx.
        Credentials are dropped at the first hop to another origin.
    IDEMPOTENCY_HEADER : `ClassVar[str | None]`
        The header this API reads an idempotency key from. Setting it
        sends a generated key with every POST and PATCH that names none,
        which makes them safe to retry.
    """

    HOST:         ClassVar[str | None]                    = None
    QUERY_PARAMS: ClassVar[Mapping[str, str]]             = {}
    HEADERS:      ClassVar[Mapping[str, str]]             = {}
    ADAPTER:      ClassVar[type[ResponseAdapter] | None]   = None
    ERRORS:       ClassVar[Mapping[int, ErrorRule]]        = {}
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
    ) -> None:
        resolved = host or type(self).HOST
        if not resolved:
            raise ConfigurationError(
                f"{type(self).__name__} has no host; set HOST on the class "
                f"or pass host= to the constructor",
            )

        chosen = transport if transport is not None else (
            self.default_transport()
        )
        defaults = {**type(self).QUERY_PARAMS, **(params or {})}

        self.host      = resolved.rstrip("/")
        self.closed    = False
        self.transport = self.check_transport(chosen)
        self.bound: dict[str, object] = dict(bound or {})

        self.runtime = Runtime(
            transport          = self.transport,
            base_url           = self.host,
            adapter            = adapter or self.default_adapter(),
            auth               = auth,
            headers            = {**type(self).HEADERS, **(headers or {})},
            query_params       = tuple(defaults.items()),
            timeout            = timeout,
            cache              = self.check_cache(cache),
            on_response        = on_response,
            on_request         = on_request,
            errors             = self.error_map(),
            retry              = retry,
            deadline           = deadline,
            codecs             = {**DEFAULT_CODECS, **type(self).CODECS},
            max_redirects      = type(self).MAX_REDIRECTS,
            idempotency_header = type(self).IDEMPOTENCY_HEADER,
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
            return declared()
        return StdlibAdapter()

    def error_map(self) -> dict[int, ErrorRule]:
        """Return this client's status overrides, merged down the MRO.

        A subclass's `ERRORS` wins over the class it inherited from, so
        one client may extend another's map rather than replacing it.
        """
        merged: dict[int, ErrorRule] = {}
        for klass in reversed(type(self).__mro__):
            declared = klass.__dict__.get("ERRORS")
            if declared:
                merged.update(declared)
        return merged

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
        """Return the absolute URL of one path, or of a URL as given."""
        runtime = self.require_runtime()
        if path.startswith(("http://", "https://")):
            return path
        full = PathTemplate.parse(path)
        return runtime.url_for(full.render({**self.bound, **values}))

    def __repr__(self) -> str:
        state = "closed" if self.closed else "open"
        return f"<{type(self).__name__} {self.host} {state}>"


class Client(BaseClient):
    """A client whose operations block until their response arrives.

    Closing it closes the transport, unless the transport was handed an
    externally managed HTTPX client, which it never owns.

    Examples
    --------
    .. code-block:: python

        with Congress(api_key=key) as congress:
            page = congress.bills.list(limit=50)
    """

    def default_transport(self) -> Any:
        """Return a new blocking HTTPX transport."""
        return HTTPXTransport()

    def check_transport(self, transport: Any) -> Any:
        """Return `transport` if its `send` does not need awaiting."""
        return require_sync(transport)

    def check_cache(
        self,
        cache: Cache | AsyncCache | None,
    ) -> Cache | AsyncCache | None:
        """Return `cache` if its `get` does not need awaiting.

        Raises
        ------
        `ConfigurationError`
            If it does, since nothing here can await it.
        """
        if cache is not None and iscoroutinefunction(cache.get):
            raise ConfigurationError(
                f"{type(cache).__name__}.get() is a coroutine function; a "
                f"blocking client needs a cache satisfying Cache",
            )
        return cache

    def close(self) -> None:
        """Close the transport and mark this client unusable.

        Calling it twice is safe; the second call does nothing.
        """
        if self.closed:
            return
        self.closed = True
        self.transport.close()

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
        """Send one request no operation declares.

        For a call decided at run time, an endpoint not yet declared, or
        a presigned URL. It gets the same retries, error map and codecs
        a declared operation does.

        Parameters
        ----------
        path
            Relative to the host, with ``{placeholders}``, or a complete
            URL. One on another origin is sent without credentials.
        response
            What to decode the body into, as a return annotation would
            name it.
        path_params
            Values for the placeholders in `path`.
        params
            Query parameters. A `None` value is omitted.
        media_type
            The body's ``Content-Type``.

        Examples
        --------
        .. code-block:: python

            api.request("GET", "/items/{id}", Item, {"id": 1})
        """
        runtime = self.require_runtime()
        url     = self.url_for(path, path_params or {})
        call    = direct_call(
            runtime, method, url, response, params, headers, body, media_type,
            options, True,
        )
        reply  = run_sync(runtime, call)
        errors = runtime.errors
        return cast("T", decode_result(runtime, reply, response, errors))

    def follow[T](self, url: str, response: type[T]) -> T:
        """Return one URL an API supplied, decoded into `response`.

        Built for a pagination link or a next-page cursor. The URL is
        sent as given, its query neither reordered nor added to, and
        credentials go with it only on the client's own origin.

        Parameters
        ----------
        response
            The model to decode into. `Response` returns the response
            itself, and `bytes` its raw body.

        Examples
        --------
        .. code-block:: python

            page = congress.bills.list(limit=5)
            while page.pagination.next:
                page = congress.follow(page.pagination.next, BillPage)
        """
        runtime = self.require_runtime()
        call    = follow_call(runtime, url, response)
        reply   = run_sync(runtime, call)
        errors  = runtime.errors
        return cast("T", decode_result(runtime, reply, response, errors))

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


class AsyncClient(BaseClient):
    """A client whose operations are awaited.

    Never creates or manages an event loop. Closing it closes the
    transport, unless the transport was handed an externally managed
    HTTPX client.

    Examples
    --------
    .. code-block:: python

        async with Minecraft(auth=BearerAuth(token)) as mc:
            page = await mc.servers.list(limit=20)
    """

    def default_transport(self) -> Any:
        """Return a new awaiting HTTPX transport."""
        return AsyncHTTPXTransport()

    def check_transport(self, transport: Any) -> Any:
        """Return `transport` if its `send` needs awaiting."""
        return require_async(transport)

    async def close(self) -> None:
        """Close the transport and mark this client unusable.

        Calling it twice is safe; the second call does nothing.
        """
        if self.closed:
            return
        self.closed = True
        await self.transport.close()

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
        """Send one request no operation declares.

        For a call decided at run time, an endpoint not yet declared, or
        a presigned URL. It gets the same retries, error map and codecs
        a declared operation does.

        Parameters
        ----------
        path
            Relative to the host, with ``{placeholders}``, or a complete
            URL. One on another origin is sent without credentials.
        response
            What to decode the body into, as a return annotation would
            name it.
        path_params
            Values for the placeholders in `path`.
        params
            Query parameters. A `None` value is omitted.
        media_type
            The body's ``Content-Type``.

        Examples
        --------
        .. code-block:: python

            await api.request("GET", "/items/{id}", Item, {"id": 1})
        """
        runtime = self.require_runtime()
        url     = self.url_for(path, path_params or {})
        call    = direct_call(
            runtime, method, url, response, params, headers, body, media_type,
            options, True,
        )
        reply  = await run_async(runtime, call)
        errors = runtime.errors
        return cast("T", decode_result(runtime, reply, response, errors))

    async def follow[T](self, url: str, response: type[T]) -> T:
        """Return one URL an API supplied, decoded into `response`.

        Built for a pagination link or a next-page cursor. The URL is
        sent as given, its query neither reordered nor added to, and
        credentials go with it only on the client's own origin.

        Parameters
        ----------
        response
            The model to decode into. `Response` returns the response
            itself, and `bytes` its raw body.

        Examples
        --------
        .. code-block:: python

            page = await congress.bills.list(limit=5)
            while page.pagination.next:
                page = await congress.follow(page.pagination.next, BillPage)
        """
        runtime = self.require_runtime()
        call    = follow_call(runtime, url, response)
        reply   = await run_async(runtime, call)
        errors  = runtime.errors
        return cast("T", decode_result(runtime, reply, response, errors))

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()
