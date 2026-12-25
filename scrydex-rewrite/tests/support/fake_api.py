"""A Scrydex API answered from records a test can change as it goes."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urlsplit
import json

from endpoint import Response

from scrydex.config import ScrydexConfig

from support.payloads import payload
from support.scripted import SENTINEL, SlowTransport

if TYPE_CHECKING:
    from endpoint import Request
    from scrydex.clients import BaseClient


__all__ = (
    "FakeAPI",
    "USAGE_PATH",
)


USAGE_PATH = "/account/v1/usage"


class FakeAPI:
    """Answers by path. A list is served in pages, and anything else whole.

    Attributes
    ----------
    served : `dict[str, Any]`
        The record or the records at each path. Any other path is a 404.
    requests : `list[tuple[str, dict[str, str]]]`
        The path and query of each request, the free usage one left out.
    """

    def __init__(self, served: dict[str, Any] | None = None) -> None:
        self.served   = {USAGE_PATH: payload("usage"), **(served or {})}
        self.requests: list[tuple[str, dict[str, str]]] = []
        self.usage_reads = 0
        self.transport   = SlowTransport(fallback=self)

    @property
    def paths(self) -> list[str]:
        """The path of each billed request."""
        return [path for path, _ in self.requests]

    @property
    def pages(self) -> list[int]:
        """The page each billed request asked for."""
        return [int(query["page"]) for _, query in self.requests]

    def client[ClientT: BaseClient](
        self, client: type[ClientT], **config: Any,
    ) -> ClientT:
        """Return a client of this API, on the Growth plan by default."""
        settings = {"plan": "growth", "storage": {"enabled": False}, **config}
        return client(
            ScrydexConfig(api_key=SENTINEL, team_id="team-1", **settings),
            transport=self.transport,
        )

    def __call__(self, request: Request) -> Response:
        """Return the answer to one request."""
        path  = unquote(urlsplit(request.url).path)
        query = dict(request.params)
        if path == USAGE_PATH:
            self.usage_reads += 1
        else:
            self.requests.append((path, query))

        if path not in self.served:
            return self._answer(request, 404, {"error": "Not found"})
        held = self.served[path]
        if not isinstance(held, list):
            return self._answer(request, 200, {"data": held})
        page, size = int(query["page"]), int(query["page_size"])
        window     = held[(page - 1) * size:page * size]
        return self._answer(request, 200, {
            "data":        window,
            "page":        page,
            "page_size":   size,
            "count":       len(window),
            "total_count": len(held),
        })

    @staticmethod
    def _answer(request: Request, status: int, body: Any) -> Response:
        return Response(status, {}, json.dumps(body).encode(), request)
