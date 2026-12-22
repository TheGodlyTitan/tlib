from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import ConfigurationError
from endpoint.messages import AsyncStream

from .log_filter import (
    hide_queries,
    watch_log,
)
from .sent_cookies import fixed_jar
from .httpx_messages import (
    translate_errors,
    build_response,
    send_kwargs,
    build_head,
)

if TYPE_CHECKING:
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

    options
        Passed to the new client. ``cookies`` are sent with every request,
        and no cookie a server sets is kept: pass a `client` to keep them.

    Raises
    ------
    `ConfigurationError`
        If `client` is not an ``httpx2.AsyncClient``.
    """

    def __init__(
        self,
        client:  httpx2.AsyncClient | None = None,
        timeout: float                     = 30.0,
        **options: Any,
    ) -> None:
        import httpx2

        if client is not None and not isinstance(client, httpx2.AsyncClient):
            kind = type(client)
            raise ConfigurationError(
                f"{kind.__module__}.{kind.__qualname__} is not an "
                f"httpx2.AsyncClient; its errors and log would bypass Endpoint",
            )
        if client is None:
            options["cookies"] = fixed_jar(options.get("cookies"))
        watch_log()
        self.owns_client = client is None
        self.client      = client or httpx2.AsyncClient(
            timeout = timeout,
            **options,
        )

    async def send(self, request: Request) -> Response:
        """Return the response to `request`."""
        with translate_errors(request), hide_queries():
            raw = await self.client.request(
                **send_kwargs(request),
                follow_redirects = False,
            )
        return build_response(raw, request)

    async def stream(self, request: Request) -> AsyncStream:
        """Return the response to `request` with its body unread."""
        with translate_errors(request), hide_queries():
            built = self.client.build_request(**send_kwargs(request))
            raw   = await self.client.send(
                built,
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
