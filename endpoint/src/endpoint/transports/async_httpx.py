from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.messages import AsyncStream

from .log_filter import (
    hide_queries,
    watch_log,
)
from .client_options import read_client_options
from .httpx_errors import translate_errors
from .httpx_messages import (
    build_response,
    choose_auth,
    build_call,
    build_head,
    check_open,
)

if TYPE_CHECKING:
    from .client_options import ClientTimeout
    from collections.abc import AsyncIterator
    from types import TracebackType
    from typing import Any
    import httpx2
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "AsyncHTTPXTransport",
)


class AsyncHTTPXTransport:
    """Sends requests through an ``httpx2.AsyncClient``.

    Parameters
    ----------
    client
        An externally managed client to use instead of a new one. The
        transport does not close a client it was given.

    timeout
        Seconds a new client waits. `None` is 30, and infinity no limit. An
        ``httpx2.Timeout``, or its four numbers, is passed on as it is.
    options
        Passed to the new client. ``cookies``, ``auth``, ``params`` and
        credential ``headers`` go to the client's own origin and a
        component's `HOST`, whatever domain a cookie names, and not where a
        redirect, a link or a complete URL leads off them. No cookie a
        server sets is kept: pass a `client` to keep them. A response can
        still expire one given with a domain.

    Raises
    ------
    `ConfigurationError`
        If `client` is not an ``httpx2.AsyncClient``, or comes with a
        timeout or options, which belong to the client itself. If `timeout`
        is a number that is zero, negative or NaN. Also when a
        request is sent after a lent client was closed.
    """

    def __init__(
        self,
        client:  httpx2.AsyncClient | None = None,
        timeout: ClientTimeout             = None,
        **options: Any,
    ) -> None:
        import httpx2

        made = read_client_options(client, httpx2.AsyncClient, timeout, options)
        watch_log()
        self.owns_client = client is None
        self.client      = client or httpx2.AsyncClient(**made)

    async def send(self, request: Request) -> Response:
        """Return the response to `request`."""
        check_open(self.client)
        with translate_errors(request), hide_queries(request):
            raw = await self.client.send(
                build_call(self.client, request, self.owns_client),
                auth             = choose_auth(request, self.owns_client),
                follow_redirects = False,
            )
        return build_response(raw, request)

    async def stream(self, request: Request) -> AsyncStream:
        """Return the response to `request` with its body unread."""
        check_open(self.client)
        with translate_errors(request), hide_queries(request):
            built = build_call(self.client, request, self.owns_client)
            raw   = await self.client.send(
                built,
                auth             = choose_auth(request, self.owns_client),
                stream           = True,
                follow_redirects = False,
            )

        async def chunks() -> AsyncIterator[bytes]:
            with translate_errors(request):
                async for chunk in raw.aiter_bytes():
                    yield chunk

        return AsyncStream(build_head(raw, request), chunks(), raw.aclose)

    async def close(self) -> None:
        """Close the client, unless it was supplied from outside."""
        if self.owns_client:
            await self.client.aclose()

    async def __aenter__(self) -> AsyncHTTPXTransport:
        return self

    async def __aexit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()
