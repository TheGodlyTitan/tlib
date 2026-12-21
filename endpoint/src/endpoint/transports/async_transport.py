from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

if TYPE_CHECKING:
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "AsyncTransport",
)


@runtime_checkable
class AsyncTransport(Protocol):
    """Sends a request and awaits the response."""

    async def send(self, request: Request) -> Response:
        """Return the response to `request`.

        Raises
        ------
        `TransportError`
            If the request could not be delivered or no response
            arrived.
        """
        ...

    async def close(self) -> None:
        """Release every connection this transport holds."""
        ...
