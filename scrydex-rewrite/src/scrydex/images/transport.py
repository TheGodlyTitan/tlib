"""The transport that images are fetched through."""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace

from endpoint import AsyncStream

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from typing import Any
    from endpoint import Request, Response


__all__ = (
    "ImageTransport",
)


class ImageTransport:
    """Sends through another transport, dropping the body of any non-200.

    The connection of a dropped body is closed unread. The status and the
    headers are kept, so a redirect is still followed. Cookies, credentials
    and query parameters set on Endpoint's own transport are not sent.

    Parameters
    ----------
    inner : `Any`
        The async transport that sends the requests.
    owned : `bool`
        Whether closing this one closes `inner` too.
    """

    def __init__(self, inner: Any, owned: bool) -> None:
        self._inner = inner
        self._owned = owned

    async def send(self, request: Request) -> Response:
        """Return the response to `request`, whatever its status."""
        response: Response = await self._inner.send(request)
        return response

    async def stream(self, request: Request) -> AsyncStream:
        """Return the response to `request`, its body empty unless a 200."""
        foreign = replace(request, is_foreign=True)
        stream: AsyncStream = await self._inner.stream(foreign)
        if stream.response.status_code == 200:
            return stream
        return AsyncStream(stream.response, no_chunks(), stream.close)

    async def close(self) -> None:
        """Close the inner transport, unless it belongs to the caller."""
        if self._owned:
            await self._inner.close()


async def no_chunks() -> AsyncIterator[bytes]:
    """Yield nothing."""
    chunks: tuple[bytes, ...] = ()
    for chunk in chunks:
        yield chunk
