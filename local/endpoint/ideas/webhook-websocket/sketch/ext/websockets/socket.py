from __future__ import annotations
from typing import TYPE_CHECKING

from .errors import SocketClosedError

if TYPE_CHECKING:
    from typing import Any, Self
    from httpx2.websockets import AsyncWebSocketSession
    from endpoint.adapters import ResponseAdapter


__all__ = (
    "Socket",
)


class Socket[T]:
    """An open WebSocket whose messages are JSON.

    Iterating yields messages until the socket is closed normally. A lost
    connection raises `SocketClosedError`.
    """

    def __init__(
        self,
        session: AsyncWebSocketSession,
        adapter: ResponseAdapter,
        message: Any,
    ) -> None:
        self.session = session
        self.adapter = adapter
        self.message = message
        self.closed: SocketClosedError | None = None

    async def send(self, value: object) -> None:
        """Send one value as JSON in a text frame.

        Raises
        ------
        `RequestEncodingError`
            If JSON cannot carry `value`.
        `SocketClosedError`
            If the socket is closed.
        """
        from httpx2.websockets import WebSocketNetworkError
        from wsproto.utilities import LocalProtocolError

        text = self.adapter.encode(value).decode()
        if self.closed is not None:
            raise self.closed
        try:
            await self.session.send_text(text)
        except (WebSocketNetworkError, LocalProtocolError) as exc:
            # The close itself, with its code, may still be waiting to be
            # received, so it is not recorded here.
            raise SocketClosedError(None) from exc

    async def receive(self) -> T:
        """Return the next message.

        Raises
        ------
        `SocketClosedError`
            If the socket is closed, normally or not.
        `ResponseDecodingError`
            If the message is not JSON. The socket stays open.
        `ResponseValidationError`
            If the message does not satisfy the declared type. The socket
            stays open.
        """
        from httpx2.websockets import (
            WebSocketNetworkError,
            WebSocketDisconnect,
        )

        # HTTPX waits forever if asked again after it reported a close.
        if self.closed is not None:
            raise self.closed
        try:
            event = await self.session.receive()
        except WebSocketDisconnect as exc:
            self.closed = self.closed or SocketClosedError(exc.code, exc.reason)
            raise self.closed from exc
        except WebSocketNetworkError as exc:
            self.closed = self.closed or SocketClosedError(None)
            raise self.closed from exc

        data    = event.data  # type: ignore[attr-defined]
        content = data.encode() if isinstance(data, str) else bytes(data)
        decoded: T = self.adapter.decode(content, self.message)
        return decoded

    async def close(self, code: int = 1000, reason: str = "") -> None:
        """Close the socket. Leaving its ``async with`` block does too."""
        self.closed = self.closed or SocketClosedError(code, reason)
        await self.session.close(code, reason)

    def __aiter__(self) -> Self:
        return self

    async def __anext__(self) -> T:
        try:
            return await self.receive()
        except SocketClosedError as exc:
            if exc.is_clean:
                raise StopAsyncIteration from None
            raise
