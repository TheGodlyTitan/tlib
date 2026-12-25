"""Keep every unit test off the network and out of the real cache."""
from __future__ import annotations
from typing import TYPE_CHECKING
import socket
import os

import pytest
import httpx2

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any


__all__ = (
    "BlockedRequest",
)


LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})


class BlockedRequest(RuntimeError):
    """An attempted connection to anything but this machine."""


def refuse(host: object) -> None:
    """Raise `BlockedRequest` unless `host` is this machine."""
    if isinstance(host, bytes):
        host = host.decode()
    if host is not None and host not in LOOPBACK:
        raise BlockedRequest(f"tried to reach {host}. Everything here is offline.")


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Block name lookups and sends, leaving mocks and loopback alone."""
    lookup     = socket.getaddrinfo
    send_async = httpx2.AsyncHTTPTransport.handle_async_request
    send_sync  = httpx2.HTTPTransport.handle_request

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        refuse(host)
        return lookup(host, *args, **kwargs)

    # The transports too: an IP literal needs no name lookup.
    async def guarded_async(self: Any, request: httpx2.Request) -> httpx2.Response:
        refuse(request.url.host)
        return await send_async(self, request)

    def guarded_sync(self: Any, request: httpx2.Request) -> httpx2.Response:
        refuse(request.url.host)
        return send_sync(self, request)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(
        httpx2.AsyncHTTPTransport, "handle_async_request", guarded_async,
    )
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", guarded_sync)


@pytest.fixture(autouse=True)
def private_home(
    monkeypatch:      pytest.MonkeyPatch,
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    """Point the cache folder, the environment and `.env` at a temp folder."""
    home = tmp_path_factory.mktemp("home")
    for name in ("LOCALAPPDATA", "XDG_CACHE_HOME", "USERPROFILE", "HOME"):
        monkeypatch.setenv(name, str(home))
    for name in [key for key in os.environ if key.startswith("SCRYDEX_")]:
        monkeypatch.delenv(name)
    monkeypatch.chdir(home)
    return home
