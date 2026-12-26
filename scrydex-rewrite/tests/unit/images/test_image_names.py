"""Image names that Windows refuses, or takes for the name of another file.

It ignores letter case, and answers to a short name such as ``LONGEX~1``.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from itertools import permutations
import subprocess
import asyncio
import sys

import pytest

from endpoint import AsyncStream, Response
from endpoint.testing import AsyncMockTransport

from scrydex.config import ImagesConfig
from scrydex.images import (
    ImageClient,
    IMAGE_HOST,
)

if TYPE_CHECKING:
    from pathlib import Path
    from endpoint import Request


PAIRS = [
    pair for names in (
        ("pokemon/me1-1/large", "POKEMON/me1-1/large"),
        ("pokemon/me1-1/large", "pokemon/ME1-1/large"),
        ("pokemon/me1-1/large", "pokemon/me1-1/LARGE"),
        ("pokemon/longexpansion-1/large", "pokemon/LONGEX~1/large"),
    )
    for pair in permutations(names)
]


class EchoTransport(AsyncMockTransport):
    """Answers each URL with an image that holds the URL."""

    def __init__(self) -> None:
        super().__init__(fallback=lambda request: Response(
            200, {"content-type": "image/png"}, request.url.encode(), request,
        ))

    async def stream(self, request: Request) -> AsyncStream:
        opened = await super().stream(request)
        await asyncio.sleep(0.02)
        return opened


def build(folder: Path) -> tuple[ImageClient, EchoTransport]:
    """Return a client caching into `folder`, and its transport."""
    transport = EchoTransport()
    return ImageClient(ImagesConfig(directory=folder), transport=transport), transport


def url_of(name: str) -> str:
    """Return the URL of a game, an ID and a variant."""
    return f"https://{IMAGE_HOST}/{name}"


@pytest.mark.parametrize("names", PAIRS)
async def test_names_windows_takes_for_one_are_two_images(tmp_path, names):
    built, transport = build(tmp_path)

    for name in (*names, *names):
        assert await built.get_bytes(url_of(name)) == url_of(name).encode()

    # The first is cached, whatever became of the second.
    asked = [call.url for call in transport.calls]
    assert asked.count(url_of(names[0])) == 1


@pytest.mark.parametrize("names", PAIRS)
async def test_two_such_names_at_once_are_two_images(tmp_path, names):
    for turn in range(10):
        built, _ = build(tmp_path / str(turn))
        urls     = [url_of(name) for name in names]

        for _ in range(2):
            found = await asyncio.gather(*map(built.get_bytes, urls))
            assert found == [url.encode() for url in urls]


@pytest.mark.skipif(sys.platform != "win32", reason="junctions are Windows only")
async def test_a_linked_folder_is_cached_under_its_own_name_only(tmp_path):
    (tmp_path / "pokemon").mkdir()
    (tmp_path / "moved").mkdir()
    link = tmp_path / "pokemon/me1-1"
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(tmp_path / "moved")],
        check=True, capture_output=True,
    )
    built, transport = build(tmp_path)

    for name in ("pokemon/me1-1/large", "pokemon/ME1-1/large") * 2:
        assert await built.get_bytes(url_of(name)) == url_of(name).encode()

    assert (tmp_path / "moved/large").exists()
    asked = [call.url for call in transport.calls]
    assert asked.count(url_of("pokemon/me1-1/large")) == 1


@pytest.mark.parametrize("name", [
    "pokemon/me1-1/a*b",
    "pokemon/me1-1/a|b",
    "pokemon/me1-1/a<b",
    'pokemon/me1-1/a"b',
    "pokemon/me1-1/NUL",
    f"pokemon/me1-1/{"v" * 300}",
    "pokemon/a*b/large",
    "pokemon/NUL/large",
])
async def test_a_name_that_cannot_be_a_file_is_still_downloaded(tmp_path, name):
    built, _ = build(tmp_path)

    for _ in range(2):
        assert await built.get_bytes(url_of(name)) == url_of(name).encode()

    assert not list(tmp_path.rglob("*.part"))
