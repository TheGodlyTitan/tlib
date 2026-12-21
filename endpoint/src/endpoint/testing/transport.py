from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace

from endpoint.messages import Stream

from .chunks import chunk_body
from .router import MockRouter

if TYPE_CHECKING:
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
        full   = self.resolve(request)
        opened = Stream(
            replace(full, content=b""),
            iter(chunk_body(full.content)),
            lambda: None,
        )
        self.streams.append(opened)
        return opened

    def close(self) -> None:
        """Do nothing; a mock transport holds no connections."""
