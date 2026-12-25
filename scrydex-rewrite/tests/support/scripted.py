"""An API client whose answers a test writes in the order they are given."""
from __future__ import annotations
from typing import TYPE_CHECKING
import asyncio
import json

from endpoint import Response
from endpoint.testing import AsyncMockTransport

from scrydex.api import ApiClient
from scrydex.config import ScrydexConfig

if TYPE_CHECKING:
    from typing import Any
    from endpoint import Request


__all__ = (
    "answer",
    "api_client",
    "offline_client",
    "Script",
    "SENTINEL",
)


SENTINEL = "SENTINEL-KEY-DO-NOT-PRINT"
"""Stands for the API key, and must never appear in a log or an error."""


def answer(
    status:  int = 200,
    body:    Any = None,
    headers: dict[str, str] | None = None,
) -> Response:
    """Return a response carrying `body` as JSON, or as given if bytes."""
    content = body if isinstance(body, bytes) else json.dumps(body).encode()
    return Response(status, headers or {}, content)


class Script:
    """Gives each answer in turn, and repeats the last.

    GAP-11: a test route cannot tell pages apart by their query, so tests
    rely on the order of the requests.
    """

    def __init__(self, *answers: Response | Exception) -> None:
        self.answers = answers
        self.sent    = 0

    def __call__(self, request: Request) -> Response:
        """Return or raise the next answer."""
        given = self.answers[min(self.sent, len(self.answers) - 1)]
        self.sent += 1
        if isinstance(given, Exception):
            raise given
        return Response(
            given.status_code, given.headers, given.content, request,
        )


class SlowTransport(AsyncMockTransport):
    """Lets other tasks run before each answer, as a network does."""

    async def send(self, request: Request) -> Response:
        """Answer after one turn of the event loop."""
        # Not `asyncio.sleep`, which tests replace.
        turn = asyncio.get_running_loop().create_future()
        asyncio.get_running_loop().call_soon(turn.set_result, None)
        await turn
        return await super().send(request)


def api_client(
    *answers: Response | Exception,
    **http:   Any,
) -> tuple[ApiClient, AsyncMockTransport]:
    """Return a client giving `answers`, and the transport recording it."""
    transport = SlowTransport(fallback=Script(*answers))
    config    = ScrydexConfig(
        api_key = SENTINEL,
        team_id = "team-1",
        storage = {"enabled": False},
        http    = http,
    )
    return ApiClient(config, transport=transport), transport


def offline_client() -> ApiClient:
    """Return the session of a local client, which has no credentials."""
    return ApiClient(ScrydexConfig(storage={"enabled": False}), offline=True)
