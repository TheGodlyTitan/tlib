from __future__ import annotations
from typing import TYPE_CHECKING, Self, cast

from endpoint.messages import JSON_MEDIA
from endpoint.transports import (
    AsyncHTTPXTransport,
    require_async,
)
from endpoint.pipeline import decode_result
from endpoint.runtime import (
    direct_call,
    follow_call,
)
from endpoint.execution import run_async

from .base import BaseClient

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import TracebackType
    from typing import Any
    from endpoint.messages import RequestOptions


__all__ = (
    "AsyncClient",
)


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
