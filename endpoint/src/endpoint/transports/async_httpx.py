from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.messages import AsyncStream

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
    import httpx
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "AsyncHTTPXTransport",
)


class AsyncHTTPXTransport:
    """Sends requests through an ``httpx.AsyncClient``.

    Parameters
    ----------
    client
        An externally managed client to use instead of a new one. The
        transport does not close a client it was given.
    """

    def __init__(
        self,
        client:  httpx.AsyncClient | None = None,
        timeout: float                    = 30.0,
        **options: Any,
    ) -> None:
        import httpx

        self.owns_client = client is None
        self.client      = client or httpx.AsyncClient(
            timeout = timeout,
            **options,
        )

    async def send(self, request: Request) -> Response:
        """Return the response to `request`."""
        with translate_errors(request):
            raw = await self.client.request(**send_kwargs(request))
        return build_response(raw, request)

    async def stream(self, request: Request) -> AsyncStream:
        """Return the response to `request` with its body unread."""
        with translate_errors(request):
            built = self.client.build_request(**send_kwargs(request))
            raw   = await self.client.send(built, stream=True)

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
