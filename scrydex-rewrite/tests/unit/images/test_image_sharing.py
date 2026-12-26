"""One image asked for by several tasks, and what closing and cancelling do."""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import threading
import asyncio
import os

import pytest

from endpoint import AsyncStream, Response
from endpoint.testing import AsyncMockTransport

from scrydex.config import ImagesConfig
from scrydex.errors import (
    LibraryError,
    ImageError,
)
from scrydex.images import (
    ImageSession,
    ImageClient,
    IMAGE_HOST,
)

if TYPE_CHECKING:
    from endpoint import Request


URL = f"https://{IMAGE_HOST}/pokemon/me1-1/large"

PNG = b"\x89PNG\r\n\x1a\n" + b"unit"


class SlowTransport(AsyncMockTransport):
    """Answers after a wait, and counts how often it is closed."""

    def __init__(self, status: int = 200, seconds: float = 0.05) -> None:
        super().__init__(fallback=lambda request: Response(
            status, {"content-type": "image/png"}, PNG, request,
        ))
        self.seconds = seconds
        self.closes  = 0

    async def stream(self, request: Request) -> AsyncStream:
        opened = await super().stream(request)
        await asyncio.sleep(self.seconds)
        return opened

    async def close(self) -> None:
        self.closes += 1


def client(folder: Path, transport: AsyncMockTransport, **settings) -> ImageClient:
    """Return a client caching into `folder`."""
    if settings.get("enabled", True):
        settings["directory"] = folder
    return ImageClient(ImagesConfig(**settings), transport=transport)


# ── Sharing ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("enabled", [True, False])
async def test_simultaneous_downloads_send_one_request(tmp_path, enabled):
    transport = SlowTransport()
    built     = client(tmp_path, transport, enabled=enabled)

    found = await asyncio.gather(*(built.get_bytes(URL) for _ in range(150)))

    assert set(found) == {PNG}
    assert len(transport.calls) == 1


async def test_without_a_cache_nothing_is_kept_for_later(tmp_path):
    transport = SlowTransport()
    built     = client(tmp_path, transport, enabled=False)

    await asyncio.gather(built.get_bytes(URL), built.get_bytes(URL))
    await built.get_bytes(URL)

    assert len(transport.calls) == 2


async def test_two_images_are_two_requests(tmp_path):
    transport = SlowTransport()
    built     = client(tmp_path, transport, enabled=False)

    await asyncio.gather(
        built.get_bytes(URL),
        built.get_bytes(URL.replace("me1-1", "me1-2")),
    )

    assert len(transport.calls) == 2


async def test_a_failure_is_shared_and_not_sent_again(tmp_path):
    transport = SlowTransport(404)
    built     = client(tmp_path, transport)

    found = await asyncio.gather(
        *(built.get_bytes(URL) for _ in range(20)), return_exceptions=True,
    )

    assert {type(each) for each in found} == {ImageError}
    assert len(transport.calls) == 1


async def test_cancelling_one_download_leaves_the_others(tmp_path):
    transport = SlowTransport(seconds=0.5)
    built     = client(tmp_path, transport)

    first  = asyncio.create_task(built.get_bytes(URL))
    second = asyncio.create_task(built.get_bytes(URL))
    # Long enough for both to be waiting for the one request.
    await asyncio.sleep(0.2)
    first.cancel()

    assert await second == PNG
    with pytest.raises(asyncio.CancelledError):
        await first
    assert len(transport.calls) == 1


# ── Files ────────────────────────────────────────────────────────────────────

async def test_files_are_read_and_written_off_the_event_loop(tmp_path, monkeypatch):
    threads: set[int] = set()
    read_bytes, write_bytes = Path.read_bytes, Path.write_bytes
    unlink = Path.unlink

    def read(self: Path) -> bytes:
        threads.add(threading.get_ident())
        return read_bytes(self)

    def write(self: Path, data: bytes) -> int:
        threads.add(threading.get_ident())
        return write_bytes(self, data)

    monkeypatch.setattr(Path, "read_bytes", read)
    def remove(self: Path, missing_ok: bool = False) -> None:
        threads.add(threading.get_ident())
        unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "write_bytes", write)
    monkeypatch.setattr(Path, "unlink", remove)
    built = client(tmp_path, SlowTransport())

    await built.download(URL, tmp_path / "out.png")
    await built.get_bytes(URL)
    assert await built.prune(0)

    assert threads and threading.get_ident() not in threads


async def test_a_cancelled_write_is_over_when_the_download_ends(
    tmp_path, monkeypatch,
):
    writing, go_on = threading.Event(), threading.Event()
    write_bytes    = Path.write_bytes

    def write(self: Path, data: bytes) -> int:
        writing.set()
        go_on.wait(5)
        return write_bytes(self, data)

    built = client(tmp_path / "cache", SlowTransport())
    await built.get_bytes(URL)
    monkeypatch.setattr(Path, "write_bytes", write)

    task = asyncio.create_task(built.download(URL, tmp_path / "out.png"))
    await asyncio.to_thread(writing.wait, 5)
    for _ in range(2):
        task.cancel()
        await asyncio.sleep(0.05)
        assert not task.done()
    go_on.set()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert (tmp_path / "out.png").read_bytes() == PNG
    assert not list(tmp_path.rglob("*.part"))


@pytest.mark.parametrize("fails", [True, False])
async def test_cancelling_during_a_cache_write_leaves_no_part(
    tmp_path, monkeypatch, fails,
):
    writing, go_on = threading.Event(), threading.Event()
    replace        = os.replace

    def held(source: Path, target: Path) -> None:
        writing.set()
        go_on.wait(5)
        if fails:
            raise OSError("disk full")
        replace(source, target)

    monkeypatch.setattr(os, "replace", held)
    built = client(tmp_path, SlowTransport())

    task = asyncio.create_task(built.get_bytes(URL))
    await asyncio.to_thread(writing.wait, 5)
    task.cancel()
    await asyncio.sleep(0.05)
    go_on.set()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert not list(tmp_path.rglob("*.part"))
    assert (tmp_path / "pokemon/me1-1/large").exists() is not fails


# ── Closing ──────────────────────────────────────────────────────────────────

async def test_closing_between_two_hops_sends_no_more(tmp_path):
    class ClosingTransport(AsyncMockTransport):
        async def stream(self, request: Request) -> AsyncStream:
            opened = await super().stream(request)
            await built.aclose()
            return opened

    transport = ClosingTransport(fallback=lambda request: Response(
        302, {"location": "/pokemon/me1-1/other"}, b"", request,
    ))
    built = client(tmp_path, transport)

    with pytest.raises(LibraryError, match="closed"):
        await built.get_bytes(URL)

    assert len(transport.calls) == 1


async def test_a_transport_that_was_given_is_left_open(tmp_path):
    transport = SlowTransport()
    built     = client(tmp_path, transport)

    await built.aclose()

    assert transport.closes == 0


async def test_its_own_transport_is_closed_once(tmp_path, monkeypatch):
    transport = SlowTransport()
    monkeypatch.setattr(ImageSession, "default_transport", lambda self: transport)
    built = ImageClient(ImagesConfig(directory=tmp_path))

    await asyncio.gather(built.aclose(), built.aclose())
    await built.aclose()

    assert transport.closes == 1
