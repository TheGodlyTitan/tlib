from __future__ import annotations
from typing import TYPE_CHECKING
from collections.abc import AsyncIterable
from dataclasses import replace

from endpoint.errors import TransportError
from endpoint.messages import AsyncStream
from endpoint.transports import read_upload_async

from .chunks import chunk_body
from .router import MockRouter

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "AsyncMockTransport",
)


class AsyncMockTransport(MockRouter):
    """Answers an async client's requests from routes.

    Satisfies `AsyncTransport`. A sibling of `MockTransport` rather than
    a subclass: one awaits and the other does not, so neither can stand
    in for the other.

    Examples
    --------
    .. code-block:: python

        transport = AsyncMockTransport([
            Route.json("GET", "/v1/servers/srv_001", {"id": "srv_001"}),
        ])
        async with Minecraft(transport=transport) as client:
            await client.servers.retrieve("srv_001")
    """

    async def send(self, request: Request) -> Response:
        """Return the canned response for `request`."""
        return self.resolve(await read_body(request))

    async def stream(self, request: Request) -> AsyncStream:
        """Return the canned response as an open stream.

        Every one is kept in `streams`, so a test can assert it was
        closed.
        """
        full = self.resolve(await read_body(request))

        def refuse_closed() -> None:
            if opened.closed:
                raise TransportError(f"{request} failed: the stream is closed")

        async def chunks() -> AsyncIterator[bytes]:
            # As a real transport does, refuse once closed.
            refuse_closed()
            for chunk in chunk_body(full.content):
                refuse_closed()
                yield chunk

        async def closer() -> None:
            return None

        opened = AsyncStream(replace(full, content=b""), chunks(), closer)
        self.streams.append(opened)
        return opened

    async def close(self) -> None:
        """Do nothing; a mock transport holds no connections."""


async def read_body(request: Request) -> Request:
    """Return `request` with a body it had to await read into bytes."""
    if not isinstance(request.content, AsyncIterable):
        return request
    chunks = [chunk async for chunk in read_upload_async(request)]
    return replace(request, content=b"".join(chunks))
