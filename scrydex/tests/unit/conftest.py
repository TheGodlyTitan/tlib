"""Offline unit tests with an optional prebuilt database."""
from __future__ import annotations
from typing import TYPE_CHECKING
import asyncio
import shutil

import pytest
import httpx

from scrydex.storage import ScrydexStorage

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "BlockedRequest",
)


class BlockedRequest(RuntimeError):
    """An attempted request through the real async HTTP transport."""


@pytest.fixture(autouse=True)
def no_network(
    request:     pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Block real HTTPX requests while allowing mock transports."""
    test = request.node.name

    async def blocked(
        self:         httpx.AsyncHTTPTransport,
        http_request: httpx.Request,
        **kwargs:     Any,
    ) -> httpx.Response:
        """Raise `BlockedRequest` with the test name, method and URL."""
        # Request headers can contain credentials.
        raise BlockedRequest(
            f"{test} tried to send {http_request.method} "
            f"{http_request.url}. Everything here is offline.",
        )

    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", blocked,
    )


@pytest.fixture(scope="session")
def template(tmp_path_factory):
    """Return the closed database template shared by the session."""
    path = tmp_path_factory.mktemp("template") / "template.db"

    async def build():
        storage = ScrydexStorage(path)
        await storage.connection()
        await storage.close()

    asyncio.run(build())
    return path


@pytest.fixture
def db_path(template, tmp_path):
    """Return a fresh copy of the schema for this test."""
    path = tmp_path / "test.db"
    shutil.copyfile(template, path)
    return path
