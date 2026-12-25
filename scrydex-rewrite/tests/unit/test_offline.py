"""The network block and the private cache folder the suite relies on."""
from __future__ import annotations
from pathlib import Path
import socket

import pytest
import httpx2


# By name: `conftest` is not importable under `--import-mode=importlib`.
BLOCKED = "Everything here is offline"


@pytest.mark.parametrize("url", ["http://192.0.2.1/", "https://api.scrydex.com/"])
async def test_a_real_request_is_refused(url):
    async with httpx2.AsyncClient() as client:
        with pytest.raises(RuntimeError, match=BLOCKED):
            await client.get(url)


def test_a_name_lookup_is_refused():
    with pytest.raises(RuntimeError, match=BLOCKED):
        socket.getaddrinfo("api.scrydex.com", 443)


def test_the_home_folder_is_private(private_home):
    assert Path.home() == private_home
