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
from typing import TYPE_CHECKING, ClassVar, cast
from dataclasses import replace

from .errors import ConfigurationError
from .adapters import DictAdapter
from .auth import CREDENTIAL_HEADERS
from .request import OpMethod, Request
from .runtime import Runtime
from .pipeline import decode_followed
from .transport import (
    AsyncHTTPXTransport,
    HTTPXTransport,
    require_async,
    require_sync,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import TracebackType
    from typing import Any

    from .adapters import ResponseAdapter
    from .runtime import ResponseObserver
    from .errors import HTTPStatusError
    from .cache import AsyncCache, Cache
    from .auth import Auth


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
    ERRORS : `ClassVar[Mapping[int, type[HTTPStatusError]]]`
        Status-to-exception overrides for every operation under this
        client. An API answering an authentication failure with 403
        rather than 401 is corrected once here, instead of on every
        namespace.
    """

    HOST:         ClassVar[str | None]                    = None
    QUERY_PARAMS: ClassVar[Mapping[str, str]]             = {}
    HEADERS:      ClassVar[Mapping[str, str]]             = {}
    ADAPTER:      ClassVar[type[ResponseAdapter] | None]   = None
    ERRORS:       ClassVar[Mapping[int, type[HTTPStatusError]]] = {}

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
            transport    = self.transport,
            base_url     = self.host,
            adapter      = adapter or self.default_adapter(),
            auth         = auth,
            headers      = {**type(self).HEADERS, **(headers or {})},
            query_params = tuple(defaults.items()),
            timeout      = timeout,
            cache        = cache,
            on_response  = on_response,
            errors       = self.error_map(),
        )

    # ── Subclass Hooks ───────────────────────────────────────────────────────

    def default_adapter(self) -> ResponseAdapter:
        """Return the adapter to use when the caller supplied none.

        Instantiates `ADAPTER` where a subclass declares one, so an SDK
        names its model library once on the class rather than at every
        call site. Falls back to `DictAdapter`, which returns parsed
        JSON and depends on nothing.
        """
        declared = type(self).ADAPTER
        if declared is not None:
            return declared()
        return DictAdapter()

    def error_map(self) -> dict[int, type[HTTPStatusError]]:
        """Return this client's status overrides, merged down the MRO.

        A subclass's `ERRORS` wins over the class it inherited from, so
        one client may extend another's map rather than replacing it.
        """
        merged: dict[int, type[HTTPStatusError]] = {}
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

    def follow_request(self, url: str) -> Request:
        """Return the GET request for one URL an API supplied.

        Built for a URL read out of a response body -- a pagination
        link, a next-page cursor -- rather than from a declaration. The
        URL is sent as given: its query is neither reordered nor
        re-encoded, so a signed or filtered link survives intact.

        Credentials are attached only when the URL is on the client's own
        origin. A link pointing elsewhere is still followed, with every
        header in `CREDENTIAL_HEADERS` removed, because a response body
        is data and may name any host it likes.
        """
        runtime = self.require_runtime()
        request = Request(
            method  = OpMethod.GET,
            url     = url,
            headers = dict(runtime.headers),
            timeout = runtime.timeout,
        )

        if not runtime.is_own_origin(url):
            kept = {
                name: value for name, value in request.headers.items()
                if name.lower() not in CREDENTIAL_HEADERS
            }
            return replace(request, headers=kept)

        if runtime.auth is not None:
            request = runtime.auth.apply(request)
        return request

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

    def close(self) -> None:
        """Close the transport and mark this client unusable.

        Calling it twice is safe; the second call does nothing.
        """
        if self.closed:
            return
        self.closed = True
        self.transport.close()

    def follow[T](self, url: str, response: type[T]) -> T:
        """Return one URL an API supplied, decoded into `response`.

        The companion to `follow_request`, which documents how the URL
        is sent and when credentials are attached.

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
        runtime  = self.require_runtime()
        request  = self.follow_request(url)
        received = self.transport.send(request)
        return cast("T", decode_followed(runtime, received, response))

    def __enter__(self) -> Client:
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

    async def follow[T](self, url: str, response: type[T]) -> T:
        """Return one URL an API supplied, decoded into `response`.

        The companion to `follow_request`, which documents how the URL
        is sent and when credentials are attached.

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
        runtime  = self.require_runtime()
        request  = self.follow_request(url)
        received = await self.transport.send(request)
        return cast("T", decode_followed(runtime, received, response))

    async def __aenter__(self) -> AsyncClient:
        return self

    async def __aexit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()
