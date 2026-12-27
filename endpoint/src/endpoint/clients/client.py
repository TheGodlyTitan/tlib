from __future__ import annotations
from typing import TYPE_CHECKING, Self, overload
from inspect import iscoroutinefunction

from endpoint.errors import ConfigurationError
from endpoint.messages import JSON_MEDIA
from endpoint.transports import (
    HTTPXTransport,
    require_sync,
)
from endpoint.engine import (
    decode_result,
    follow_call,
    run_sync,
)

from .base import BaseClient
from .checks import check_observer

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import TracebackType
    from typing import Any
    from endpoint.messages import RequestOptions
    from endpoint.auth import Auth
    from endpoint.cache import (
        AsyncCache,
        Cache,
    )
    from endpoint.transports import SyncTransport
    from endpoint.engine import BeforeSend


__all__ = (
    "Client",
)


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

    transport: SyncTransport

    def default_transport(self) -> SyncTransport:
        """Return a new blocking HTTPX transport."""
        return HTTPXTransport()

    def check_transport(self, transport: Any) -> SyncTransport:
        """Return `transport` if its `send` does not need awaiting."""
        return require_sync(transport)

    def check_awaited(
        self,
        auth:        Auth | None,
        cache:       Cache | AsyncCache | None,
        before_send: BeforeSend | None,
    ) -> None:
        """Raise if a setting needs awaiting, which nothing here can do.

        Raises
        ------
        `ConfigurationError`
            If `before_send`, the `get` of `cache` or the `refresh` of
            `auth` is a coroutine function.
        """
        check_observer("before_send", before_send)
        if iscoroutinefunction(getattr(auth, "refresh", None)):
            raise ConfigurationError(
                f"{type(auth).__name__}.refresh() is a coroutine function, "
                f"which a blocking client cannot await",
            )
        if iscoroutinefunction(getattr(cache, "get", None)):
            raise ConfigurationError(
                f"{type(cache).__name__}.get() is a coroutine function; a "
                f"blocking client needs a cache satisfying Cache",
            )

    def close(self) -> None:
        """Close the transport and mark this client unusable.

        Calling it twice is safe; the second call does nothing.
        """
        if self.closed:
            return
        self.closed = True
        self.transport.close()

    @overload
    def request[T](
        self,
        method:      str,
        path:        str,
        response:    type[T],
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str | None] | None = None,
        body:        object                      = None,
        media_type:  str                         = JSON_MEDIA,
        options:     RequestOptions | None       = None,
    ) -> T: ...
    @overload
    def request(
        self,
        method:      str,
        path:        str,
        response:    Any,
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str | None] | None = None,
        body:        object                      = None,
        media_type:  str                         = JSON_MEDIA,
        options:     RequestOptions | None       = None,
    ) -> Any: ...
    def request(
        self,
        method:      str,
        path:        str,
        response:    Any,
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str | None] | None = None,
        body:        object                      = None,
        media_type:  str                         = JSON_MEDIA,
        options:     RequestOptions | None       = None,
    ) -> Any:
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
            name it. A type checker reads a union as `Any`.
        path_params
            Values for the placeholders in `path`. One that names no
            placeholder raises `RequestValidationError`.
        params
            Query parameters. A `None` value is omitted.
        media_type
            The body's ``Content-Type``.

        Examples
        --------
        .. code-block:: python

            api.request("GET", "/items/{id}", Item, {"id": 1})
        """
        runtime, call = self._direct_call(
            method, path, response, path_params, params, headers, body,
            media_type, options,
        )
        reply = run_sync(runtime, call)
        return decode_result(runtime, call, reply, response)

    @overload
    def follow[T](self, url: str, response: type[T]) -> T: ...
    @overload
    def follow(self, url: str, response: Any) -> Any: ...
    def follow(self, url: str, response: Any) -> Any:
        """Return one URL an API supplied, decoded into `response`.

        Built for a pagination link or a next-page cursor. The URL is
        sent as given, its query neither reordered nor added to, and
        credentials go with it only on the client's own origin.

        Parameters
        ----------
        url
            A complete URL, or one relative to the client's host.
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
        return decode_result(runtime, call, reply, response)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
