from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

if TYPE_CHECKING:
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "SyncTransport",
)


@runtime_checkable
class SyncTransport(Protocol):
    """Sends a request and blocks until the response arrives."""

    def send(self, request: Request) -> Response:
        """Return the response to `request`.

        Raises
        ------
        `TransportError`
            If the request could not be delivered or no response
            arrived.
        """
        ...

    def close(self) -> None:
        """Release every connection this transport holds."""
        ...
