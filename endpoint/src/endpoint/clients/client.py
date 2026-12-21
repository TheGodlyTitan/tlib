from __future__ import annotations
from typing import TYPE_CHECKING, Self, cast
from inspect import iscoroutinefunction

from endpoint.errors import ConfigurationError
from endpoint.messages import JSON_MEDIA
from endpoint.transports import (
    HTTPXTransport,
    require_sync,
)
from endpoint.pipeline import decode_result
from endpoint.runtime import (
    direct_call,
    follow_call,
)
from endpoint.execution import run_sync

from .base import BaseClient

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import TracebackType
    from typing import Any
    from endpoint.messages import RequestOptions
    from endpoint.cache import (
        AsyncCache,
        Cache,
    )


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
