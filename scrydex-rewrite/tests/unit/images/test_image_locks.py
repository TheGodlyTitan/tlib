"""The image folder while Windows holds one of its files open.

Windows refuses to delete, replace or open a file another handle has opened
without sharing it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
import subprocess
import threading
import asyncio
import time
import sys
import os

import pytest

from endpoint import Response
from endpoint.testing import AsyncMockTransport

from scrydex.config import ImagesConfig
from scrydex.errors import ImageError
from scrydex.images import (
    PART_MAX_AGE,
    PART_SUFFIX,
    write_atomic,
    prune_folder,
    ImageClient,
    ImageCache,
    IMAGE_HOST,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from endpoint import Request


pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="only Windows locks an open file",
)

URL = f"https://{IMAGE_HOST}/pokemon/me1-1/large"

PNG = b"\x89PNG\r\n\x1a\n" + b"unit"


@contextmanager
def locked(path: Path) -> Iterator[None]:
    """Hold a file open, sharing it with nobody."""
    import _winapi

    handle = _winapi.CreateFile(
        str(path), _winapi.GENERIC_READ, 0, 0, _winapi.OPEN_EXISTING, 0, 0,
    )
    try:
        yield
    finally:
        _winapi.CloseHandle(handle)


def plant(folder: Path, name: str, age: float) -> Path:
    """Write a 100 byte cache file of an age in seconds."""
    path  = folder / name
    stamp = time.time() - age
    path.write_bytes(b"x" * 100)
    os.utime(path, (stamp, stamp))
    return path


def make_junction(link: Path, target: Path) -> None:
    """Make `link` a junction to the folder `target`."""
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        check=True, capture_output=True,
    )


def test_a_prune_skips_a_locked_image_and_takes_the_next(tmp_path):
    oldest = plant(tmp_path, "a", age=30)
    older  = plant(tmp_path, "b", age=20)
    newest = plant(tmp_path, "c", age=10)

    with locked(oldest):
        assert prune_folder(tmp_path, 200) == 1

    assert oldest.exists() and not older.exists() and newest.exists()


def test_a_prune_skips_an_image_that_is_being_read(tmp_path):
    image = plant(tmp_path, "a", age=30)

    with image.open("rb"):
        assert prune_folder(tmp_path, 0) == 0

    assert image.exists()


def test_a_prune_skips_a_locked_part(tmp_path):
    part  = plant(tmp_path, f"a{PART_SUFFIX}", age=PART_MAX_AGE + 1)
    image = plant(tmp_path, "b", age=30)

    with locked(part):
        assert prune_folder(tmp_path, 0) == 1

    assert part.exists() and not image.exists()


async def test_a_locked_image_is_fetched_again(tmp_path):
    def handler(request: Request) -> Response:
        # Unlocked by the time the new copy is written.
        lock.__exit__(None, None, None)
        return Response(200, {"content-type": "image/png"}, PNG, request)

    image = tmp_path / "pokemon/me1-1/large"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"old")
    transport = AsyncMockTransport(fallback=handler)
    built     = ImageClient(ImagesConfig(directory=tmp_path), transport=transport)

    lock = locked(image)
    lock.__enter__()

    assert await built.get_bytes(URL) == PNG
    assert image.read_bytes() == PNG
    await built.aclose()


async def test_a_write_waits_for_a_read_of_the_same_image(tmp_path, monkeypatch):
    def handler(request: Request) -> Response:
        return Response(200, {"content-type": "image/png"}, PNG, request)

    def slow_read(self: Path) -> bytes:
        with self.open("rb") as file:
            reading.set()
            time.sleep(0.3)
            return file.read()

    reading = threading.Event()
    image   = tmp_path / "pokemon/me1-1/large"
    image.parent.mkdir(parents=True)
    plant(image.parent, "large", age=30)

    keeping, replacing = (
        ImageClient(
            ImagesConfig(directory=tmp_path, ttl=ttl),
            transport=AsyncMockTransport(fallback=handler),
        )
        for ttl in (None, timedelta(seconds=1))
    )
    monkeypatch.setattr(Path, "read_bytes", slow_read)

    kept = asyncio.create_task(keeping.get_bytes(URL))
    await asyncio.to_thread(reading.wait, 5)

    assert await replacing.get_bytes(URL) == PNG
    assert await kept == b"x" * 100
    monkeypatch.undo()
    assert image.read_bytes() == PNG


@pytest.mark.parametrize("kind", ["junction", "symlink"])
def test_a_prune_does_not_leave_through_a_link(tmp_path, monkeypatch, kind):
    folder  = tmp_path / "cache"
    outside = tmp_path / "outside"
    folder.mkdir()
    outside.mkdir()
    kept  = plant(outside, "kept", age=30)
    image = plant(folder, "a", age=20)
    link  = folder / "link"
    # Newer than the junction, so the junction's turn comes.
    newest = plant(folder, "b", age=-60)
    make_junction(link, outside)
    if kind == "symlink":
        # Making one needs a privilege, so a junction stands in for it.
        monkeypatch.setattr(Path, "is_junction", lambda self: False)
        monkeypatch.setattr(os.path, "islink", lambda path: Path(path) == link)

    assert prune_folder(folder, 0) == 2
    assert not image.exists() and not newest.exists()
    assert kept.exists() and link.exists()


@pytest.mark.parametrize("linked", ["pokemon", "pokemon/me1-1"])
@pytest.mark.parametrize("kind", ["is_junction", "is_symlink"])
def test_a_url_does_not_leave_through_a_link(tmp_path, monkeypatch, linked, kind):
    folder  = tmp_path / "cache"
    outside = tmp_path / "outside"
    outside.mkdir()
    link = folder / linked
    link.parent.mkdir(parents=True)
    make_junction(link, outside)
    # Making a symlink needs a privilege, so a junction stands in for one.
    monkeypatch.setattr(Path, "is_junction", lambda self: False)
    monkeypatch.setattr(Path, kind, lambda self: self == link)

    with pytest.raises(ImageError, match="outside the cache"):
        ImageCache(folder).path_for(URL)


def test_a_junction_within_the_cache_is_used(tmp_path):
    (tmp_path / "moved").mkdir()
    make_junction(tmp_path / "pokemon", tmp_path / "moved")
    cache = ImageCache(tmp_path)

    write_atomic(cache.path_for(URL), PNG)

    assert (tmp_path / "moved/me1-1/large").read_bytes() == PNG
    assert cache.read(cache.path_for(URL)) == PNG


def test_a_path_is_found_while_its_file_is_replaced(tmp_path):
    def replace() -> None:
        while not done.is_set():
            write_atomic(tmp_path / "pokemon/me1-1/large", PNG)

    done   = threading.Event()
    cache  = ImageCache(tmp_path)
    path   = cache.path_for(URL)
    writer = threading.Thread(target=replace)
    writer.start()
    try:
        until = time.monotonic() + 1
        while time.monotonic() < until:
            assert cache.path_for(URL) == path
    finally:
        done.set()
        writer.join()


async def test_an_image_that_cannot_be_replaced_is_still_returned(tmp_path, caplog):
    image = tmp_path / "pokemon/me1-1/large"
    image.parent.mkdir(parents=True)
    plant(image.parent, "large", age=30)
    built = ImageClient(
        ImagesConfig(directory=tmp_path, ttl=timedelta(seconds=1)),
        transport=AsyncMockTransport(fallback=lambda request: Response(
            200, {"content-type": "image/png"}, PNG, request,
        )),
    )

    with image.open("rb"):
        assert await built.get_bytes(URL) == PNG

    assert "was not cached" in caplog.text
    assert image.read_bytes() == b"x" * 100
    assert not list(tmp_path.rglob(f"*{PART_SUFFIX}"))
