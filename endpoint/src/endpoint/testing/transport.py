from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace

from endpoint.errors import TransportError
from endpoint.messages import Stream

from .chunks import chunk_body
from .router import MockRouter

if TYPE_CHECKING:
    from collections.abc import Iterator
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "MockTransport",
)


class MockTransport(MockRouter):
    """Answers a blocking client's requests from routes.

    Satisfies `SyncTransport`, so a `Client` accepts it with no other
    change.

    Examples
    --------
    .. code-block:: python

        transport = MockTransport([
            Route.json("GET", "/v1/servers/srv_001", {"id": "srv_001"}),
        ])
        client = Minecraft(transport=transport)
        client.servers.retrieve("srv_001")
        assert transport.last.path == "/v1/servers/srv_001"
    """

    def send(self, request: Request) -> Response:
        """Return the canned response for `request`."""
        return self.resolve(request)

    def stream(self, request: Request) -> Stream:
        """Return the canned response as an open stream.

        Every one is kept in `streams`, so a test can assert it was
        closed.
        """
        full = self.resolve(request)

        def refuse_closed() -> None:
            if opened.closed:
                raise TransportError(f"{request} failed: the stream is closed")

        def chunks() -> Iterator[bytes]:
            # As a real transport does, refuse once closed.
            refuse_closed()
            for chunk in chunk_body(full.content):
                refuse_closed()
                yield chunk

        opened = Stream(replace(full, content=b""), chunks(), lambda: None)
        self.streams.append(opened)
        return opened

    def close(self) -> None:
        """Do nothing; a mock transport holds no connections."""
