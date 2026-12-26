"""The image client, offline: a mock transport and a real folder.

Ages are set with `os.utime`, since the TTL and the prune order both read
`st_mtime`.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta
from pathlib import Path
import threading
import asyncio
import time
import gc
import os

import pytest
from pydantic import HttpUrl

from endpoint import (
    ConfigurationError,
    TransportError,
    AsyncStream,
    Response,
)
from endpoint.testing import AsyncMockTransport

from scrydex.config import ImagesConfig
from scrydex.errors import (
    ConnectionFailedError,
    LibraryError,
    ImageError,
)
from scrydex.images import (
    run_file_work,
    write_atomic,
    prune_folder,
    FILE_LOCK,
    PART_MAX_AGE,
    PART_SUFFIX,
    ImageClient,
    ImageCache,
    IMAGE_HOST,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from endpoint import Request


PNG = b"\x89PNG\r\n\x1a\n" + b"unit"

URL = f"https://{IMAGE_HOST}/pokemon/me1-1/large"

# `None` is a URL that never reaches the filesystem.
CACHE_PATHS = (
    (f"https://{IMAGE_HOST}/gundam/EB01-001/large",     "gundam/EB01-001/large"),
    (f"https://{IMAGE_HOST}/gundam/EB01-logo/logo",     "gundam/EB01-logo/logo"),
    (f"https://{IMAGE_HOST}/gundam/EB01-symbol/symbol", "gundam/EB01-symbol/symbol"),
    (f"https://{IMAGE_HOST}/pokemon/me1-1/small",       "pokemon/me1-1/small"),
    ("https://evil.example.com/pokemon/me1-1/small",    None),
    (f"http://{IMAGE_HOST}/pokemon/me1-1/small",        None),
    (f"https://{IMAGE_HOST}/gundam/EB01-001",           None),
    (f"https://{IMAGE_HOST}/gundam/EB01-001/large/x",   None),
    (f"https://{IMAGE_HOST}/../../etc/passwd",          None),
    (f"https://{IMAGE_HOST}/pokemon/../small",          None),
    (f"https://{IMAGE_HOST}/pokemon/me1-1/x.part",      None),
    (f"https://{IMAGE_HOST}/",                          None),
    (f"https://{IMAGE_HOST}",                           None),
)

# Names that are another file, a stream or an escape on some system.
UNSAFE_URLS = (
    f"https://{IMAGE_HOST}/pokemon/me1-1/large:x",
    f"https://{IMAGE_HOST}/pokemon/me1-1/..\\..\\gundam\\EB01-001\\large",
    f"https://{IMAGE_HOST}/pokemon/me1-1/large.",
    f"https://{IMAGE_HOST}/pokemon/me1-1/large ",
    f"https://{IMAGE_HOST}/pokemon/... /large",
    f"https://{IMAGE_HOST}/pokemon/me1-1/lar\x00ge",
    "https://[",
)

# The image host by name, but another server, or a login sent to it.
OTHER_ORIGINS = (
    f"https://{IMAGE_HOST}:8443/pokemon/me1-1/large",
    f"https://{IMAGE_HOST}:x/pokemon/me1-1/large",
    f"https://{IMAGE_HOST}:99999/pokemon/me1-1/large",
    f"https://user:secret@{IMAGE_HOST}/pokemon/me1-1/large",
    f"https://user@{IMAGE_HOST}/pokemon/me1-1/large",
)


def png(request: Request) -> Response:
    """Return `PNG`."""
    return Response(200, {"content-type": "image/png"}, PNG, request)


def client(
    folder:  Path | None,
    handler: Callable[[Request], Response] = png,
    **settings: object,
) -> tuple[ImageClient, AsyncMockTransport]:
    """Return a client caching into `folder`, `None` being no cache."""
    if folder is None:
        settings["enabled"] = False
    transport = AsyncMockTransport(fallback=handler)
    config    = ImagesConfig(directory=folder, **settings)
    return ImageClient(config, transport=transport), transport


def files(folder: Path) -> list[str]:
    """Return every file beneath a folder."""
    return sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*") if path.is_file()
    )


def plant(folder: Path, name: str, size: int, age: float) -> Path:
    """Write a cache entry of an age in seconds and return its path."""
    path = folder / "pokemon" / name / "large"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    stamp = time.time() - age
    os.utime(path, (stamp, stamp))
    return path


# ── Paths ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("url, expected", CACHE_PATHS)
def test_the_cache_path_is_the_urls_own_path(tmp_path, url, expected):
    cache = ImageCache(tmp_path)

    if expected is None:
        with pytest.raises(ImageError):
            cache.path_for(url)
    else:
        assert cache.path_for(url) == tmp_path.resolve() / expected


def test_the_default_port_may_be_named(tmp_path):
    url = f"https://{IMAGE_HOST}:443/pokemon/me1-1/large"

    assert ImageCache(tmp_path).path_for(url) == ImageCache(tmp_path).path_for(URL)


@pytest.mark.parametrize("url", (*UNSAFE_URLS, *OTHER_ORIGINS))
async def test_an_unsafe_name_is_refused_before_anything_happens(tmp_path, url):
    with pytest.raises(ImageError):
        ImageCache(tmp_path).path_for(url)

    for folder in (tmp_path, None):
        built, transport = client(folder)

        with pytest.raises(ImageError) as raised:
            await built.get_bytes(url)

        assert raised.value.url == url
        assert not transport.calls
        assert not files(tmp_path)


# ── Fetching And Cache Hits ──────────────────────────────────────────────────

async def test_a_download_is_cached_and_not_asked_for_twice(tmp_path):
    built, transport = client(tmp_path)

    assert await built.get_bytes(URL) == PNG
    assert (tmp_path / "pokemon/me1-1/large").read_bytes() == PNG
    assert await built.get_bytes(URL) == PNG

    out = await built.download(URL, tmp_path / "out" / "me1-1.png")
    assert out.read_bytes() == PNG
    assert len(transport.calls) == 1
    assert files(tmp_path) == ["out/me1-1.png", "pokemon/me1-1/large"]
    await built.aclose()


async def test_a_url_from_a_model_is_taken(tmp_path):
    built, _ = client(tmp_path)

    assert await built.get_bytes(HttpUrl(URL)) == PNG
    assert files(tmp_path) == ["pokemon/me1-1/large"]


async def test_one_network_call_may_take_the_whole_timeout(tmp_path):
    built, transport = client(tmp_path, timeout=90)

    await built.get_bytes(URL)

    assert transport.last.timeout == 90


async def test_no_credentials_are_sent(tmp_path):
    built, transport = client(tmp_path)

    await built.get_bytes(URL)

    sent = {name.lower(): value for name, value in transport.last.headers.items()}
    assert sent["accept"] == "image/*"
    assert not {"x-api-key", "x-team-id", "authorization", "cookie"} & sent.keys()


@pytest.mark.parametrize(("status", "headers"), [
    (404, {}),
    (500, {}),
    (204, {"content-type": "image/png"}),
    (302, {}),
    (200, {"content-type": "application/json"}),
    (200, {}),
])
async def test_a_failure_raises_and_caches_nothing(tmp_path, status, headers):
    def failing(request: Request) -> Response:
        return Response(status, headers, b"{}", request)

    built, transport = client(tmp_path, failing)

    with pytest.raises(ImageError) as raised:
        await built.get_bytes(URL)

    assert raised.value.status_code == status
    assert raised.value.url == URL
    assert len(transport.calls) == 1
    assert not files(tmp_path)
    assert all(stream.closed for stream in transport.streams)


async def test_an_empty_image_raises_and_is_not_cached(tmp_path):
    def empty(request: Request) -> Response:
        return Response(200, {"content-type": "image/png"}, b"", request)

    built, _ = client(tmp_path, empty)

    with pytest.raises(ImageError, match="empty") as raised:
        await built.get_bytes(URL)

    assert raised.value.status_code == 200
    assert raised.value.url == URL
    assert not files(tmp_path)


async def test_an_empty_cached_file_is_fetched_again(tmp_path):
    cached = tmp_path / "pokemon/me1-1/large"
    cached.parent.mkdir(parents=True)
    cached.touch()
    built, transport = client(tmp_path)

    assert await built.get_bytes(URL) == PNG
    assert cached.read_bytes() == PNG
    assert len(transport.calls) == 1


async def test_no_directory_downloads_every_time_and_writes_nothing(tmp_path):
    built, transport = client(None)

    await built.get_bytes(URL)
    await built.get_bytes(URL)
    with pytest.raises(ImageError):
        await built.get_bytes("https://evil.example.com/pokemon/me1-1/small")

    assert len(transport.calls) == 2
    assert await built.prune(0) == 0


@pytest.mark.parametrize(("ttl", "requests"), [(60, 2), (0, 1), (None, 1)])
async def test_an_expired_file_is_fetched_again(tmp_path, ttl, requests):
    span             = None if ttl is None else timedelta(seconds=ttl)
    built, transport = client(tmp_path, ttl=span)

    await built.get_bytes(URL)
    await built.get_bytes(URL)
    assert len(transport.calls) == 1

    old = time.time() - 3600
    os.utime(tmp_path / "pokemon/me1-1/large", (old, old))
    await built.get_bytes(URL)

    assert len(transport.calls) == requests


# ── Redirects ────────────────────────────────────────────────────────────────

def redirecting(*locations: str) -> Callable[[Request], Response]:
    """Return a handler that redirects through `locations`, then answers."""
    remaining = list(locations)

    def handler(request: Request) -> Response:
        if not remaining:
            return png(request)
        headers = {"location": remaining.pop(0)}
        return Response(302, headers, b"", request)

    return handler


@pytest.mark.parametrize("hops", [
    ("https://evil.example.com/pokemon/me1-1/large",),
    (f"http://{IMAGE_HOST}/pokemon/me1-1/large",),
    (f"https://{IMAGE_HOST}.evil.example.com/a/b/c",),
    ("//evil.example.com/a/b/c",),
    (f"https://{IMAGE_HOST}:8443/a/b/c",),
    (f"https://{IMAGE_HOST}:99999/a/b/c",),
    (f"https://user:secret@{IMAGE_HOST}/a/b/c",),
    ("/pokemon/me1-1/other", "https://evil.example.com/a/b/c"),
])
async def test_a_redirect_off_the_image_host_is_never_sent(tmp_path, hops):
    built, transport = client(tmp_path, redirecting(*hops))

    with pytest.raises(ImageError) as raised:
        await built.get_bytes(URL)

    assert raised.value.url == URL
    assert "refused a redirect" in str(raised.value)
    assert len(transport.calls) == len(hops)
    assert all(IMAGE_HOST in call.url for call in transport.calls)
    assert not files(tmp_path)


async def test_a_redirect_within_the_image_host_is_followed(tmp_path):
    built, transport = client(tmp_path, redirecting("/pokemon/me1-1/other"))

    assert await built.get_bytes(URL) == PNG
    assert transport.paths() == ["/pokemon/me1-1/large", "/pokemon/me1-1/other"]
    assert files(tmp_path) == ["pokemon/me1-1/large"]


# ── Streaming ────────────────────────────────────────────────────────────────

class ChunkedTransport(AsyncMockTransport):
    """Streams chunks a turn apart, then raises `failure` if it has one."""

    def __init__(self, chunks: list[bytes], failure: Exception | None = None) -> None:
        super().__init__(fallback=png)
        self.chunks  = chunks
        self.failure = failure
        self.pulled  = 0

    async def stream(self, request: Request) -> AsyncStream:
        head = self.resolve(request)

        async def body() -> AsyncIterator[bytes]:
            for chunk in self.chunks:
                await asyncio.sleep(0)
                self.pulled += 1
                yield chunk
            if self.failure is not None:
                raise self.failure

        async def closer() -> None:
            return None

        opened = AsyncStream(Response(200, head.headers, b""), body(), closer)
        self.streams.append(opened)
        return opened


async def test_the_size_cap_stops_a_download_partway(tmp_path, monkeypatch):
    monkeypatch.setattr("scrydex.images.session.MAX_IMAGE_BYTES", 25)
    transport = ChunkedTransport([b"x" * 10] * 100)
    built     = ImageClient(ImagesConfig(directory=tmp_path), transport=transport)

    with pytest.raises(ImageError, match="over 25 bytes"):
        await built.get_bytes(URL)

    assert transport.pulled == 3
    assert transport.streams[0].closed
    assert not files(tmp_path)


async def test_an_image_of_exactly_the_cap_is_kept(tmp_path, monkeypatch):
    monkeypatch.setattr("scrydex.images.session.MAX_IMAGE_BYTES", 20)
    transport = ChunkedTransport([b"x" * 10] * 2)
    built     = ImageClient(ImagesConfig(directory=tmp_path), transport=transport)

    assert await built.get_bytes(URL) == b"x" * 20


async def test_an_interrupted_download_leaves_no_file(tmp_path):
    lost      = TransportError("connection reset")
    transport = ChunkedTransport([b"x" * 10], lost)
    built     = ImageClient(ImagesConfig(directory=tmp_path), transport=transport)

    with pytest.raises(ConnectionFailedError) as raised:
        await built.download(URL, tmp_path / "out.png")

    assert raised.value.path == "/pokemon/me1-1/large"
    assert transport.streams[0].closed
    assert not files(tmp_path)


@pytest.mark.parametrize(("failure", "kind"), [
    (TransportError("refused"),     ConnectionFailedError),
    (ConfigurationError("no send"), ImageError),
])
async def test_endpoints_errors_do_not_reach_the_caller(tmp_path, failure, kind):
    def failing(request: Request) -> Response:
        raise failure

    built, _ = client(tmp_path, failing)

    with pytest.raises(kind):
        await built.get_bytes(URL)


async def test_two_tasks_downloading_one_image_both_get_it(tmp_path):
    transport = ChunkedTransport([PNG[:4], PNG[4:]])
    built     = ImageClient(ImagesConfig(directory=tmp_path), transport=transport)
    target    = tmp_path / "out.png"

    paths = await asyncio.gather(
        built.download(URL, target), built.download(URL, target),
    )

    assert paths == [target, target]
    assert len(transport.calls) == 1
    assert target.read_bytes() == PNG
    assert files(tmp_path) == ["out.png", "pokemon/me1-1/large"]


async def test_a_write_that_dies_leaves_no_cache_entry(
    tmp_path, monkeypatch, caplog,
):
    built, transport = client(tmp_path)

    def crash(*args: object) -> None:
        raise OSError("disk pulled mid-write")

    monkeypatch.setattr(os, "replace", crash)
    assert await built.get_bytes(URL) == PNG
    with pytest.raises(OSError, match="mid-write"):
        await built.download(URL, tmp_path / "out.png")
    monkeypatch.undo()

    # One for each time the cache could not be written.
    assert [record.levelname for record in caplog.records] == ["WARNING"] * 2
    assert "disk pulled mid-write" in caplog.text

    assert not files(tmp_path)

    # A `.part` left by a hard crash is never a hit.
    stray = tmp_path / "pokemon/me1-1" / f"large.dead{PART_SUFFIX}"
    stray.write_bytes(PNG[:4])
    assert await built.get_bytes(URL) == PNG
    assert len(transport.calls) == 3


async def test_a_file_that_cannot_be_written_still_raises(tmp_path):
    (tmp_path / "taken").write_bytes(b"")
    built, _ = client(tmp_path / "cache")

    with pytest.raises(OSError):
        await built.download(URL, tmp_path / "taken" / "out.png")

    assert files(tmp_path) == ["cache/pokemon/me1-1/large", "taken"]


# ── Closing ──────────────────────────────────────────────────────────────────

async def test_a_closed_client_fetches_nothing_and_still_reads(tmp_path):
    built, transport = client(tmp_path)
    await built.get_bytes(URL)
    await built.aclose()
    await built.aclose()

    assert await built.get_bytes(URL) == PNG
    with pytest.raises(LibraryError, match="closed"):
        await built.get_bytes(f"https://{IMAGE_HOST}/pokemon/me1-2/large")
    assert len(transport.calls) == 1


# ── Byte Cap ─────────────────────────────────────────────────────────────────

async def test_the_cap_takes_the_oldest_download_first(tmp_path):
    a = plant(tmp_path, "a", 100, age=30)
    b = plant(tmp_path, "b", 100, age=20)
    c = plant(tmp_path, "c", 100, age=10)

    old_part = tmp_path / "pokemon/a" / f"large.old{PART_SUFFIX}"
    old_part.write_bytes(b"x" * 50)
    stamp = time.time() - PART_MAX_AGE - 1
    os.utime(old_part, (stamp, stamp))
    new_part = tmp_path / "pokemon/b" / f"large.new{PART_SUFFIX}"
    new_part.write_bytes(b"x" * 50)

    built, _ = client(tmp_path)

    assert await built.prune(max_bytes=250) == 2
    assert not a.exists() and b.exists() and c.exists()
    assert not old_part.exists()
    assert new_part.exists()


async def test_the_cap_runs_once_before_the_first_fetch(tmp_path):
    plant(tmp_path, "a", 100, age=30)
    plant(tmp_path, "b", 100, age=20)

    built, _   = client(tmp_path, max_cache_bytes=150)
    calls      = 0
    real_prune = built.prune

    async def counting_prune(max_bytes: int | None = None) -> int:
        nonlocal calls
        calls += 1
        return await real_prune(max_bytes)

    built.prune = counting_prune

    await built.get_bytes(URL)
    assert calls == 1
    assert not (tmp_path / "pokemon/a/large").exists()

    await built.get_bytes(URL)
    await built.download(URL, tmp_path / "out.png")
    assert calls == 1


def test_a_part_renamed_during_a_prune_is_skipped(tmp_path, monkeypatch):
    part = tmp_path / f"large.abc{PART_SUFFIX}"
    part.write_bytes(b"x")
    is_file = Path.is_file

    def finishes(self: Path) -> bool:
        found = is_file(self)
        if self == part:
            os.replace(part, part.with_name("large"))
        return found

    monkeypatch.setattr(Path, "is_file", finishes)

    assert prune_folder(tmp_path, 0) == 0


def test_a_file_pruned_during_a_read_is_a_miss(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "is_file", lambda self: True)

    assert ImageCache(tmp_path).read(tmp_path / "gone") is None


def test_a_file_gone_during_a_prune_is_no_error(tmp_path, monkeypatch):
    path   = plant(tmp_path, "a", 100, age=30)
    unlink = Path.unlink

    def late(self: Path, missing_ok: bool = False) -> None:
        unlink(self)
        unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", late)

    prune_folder(tmp_path, 0)
    assert not path.exists()


def test_a_prune_leaves_a_download_in_progress(tmp_path):
    part = tmp_path / f"large.abc{PART_SUFFIX}"
    part.write_bytes(b"x" * 100)

    assert prune_folder(tmp_path, 0) == 0
    assert part.exists()


async def test_a_missing_folder_has_nothing_to_prune(tmp_path):
    built, _ = client(tmp_path / "missing")

    assert await built.prune(0) == 0


async def test_a_cap_of_zero_replaces_the_configured_one(tmp_path):
    plant(tmp_path, "a", 100, age=30)
    built, _ = client(tmp_path, max_cache_bytes=1000)

    assert await built.prune() == 0
    assert await built.prune(0) == 1


async def test_two_first_downloads_prune_once(tmp_path):
    built, _ = client(tmp_path, max_cache_bytes=150)
    calls    = 0

    async def slow_prune() -> int:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.05)
        return 0

    built.prune = slow_prune
    await asyncio.gather(
        built.get_bytes(URL), built.get_bytes(URL.replace("me1-1", "me1-2")),
    )

    assert calls == 1


# ── The Folder ───────────────────────────────────────────────────────────────

def test_the_folder_is_fixed_when_the_cache_is_made(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cache = ImageCache(Path("cache"))
    (tmp_path / "other").mkdir()
    monkeypatch.chdir(tmp_path / "other")

    assert cache.path_for(URL) == tmp_path.resolve() / "cache/pokemon/me1-1/large"


def test_a_tilde_is_the_home_folder(private_home):
    cache = ImageCache(Path("~/cache"))

    assert cache.directory == private_home.resolve() / "cache"


def test_what_is_not_a_file_is_neither_opened_nor_pruned(tmp_path, monkeypatch):
    opened: list[Path] = []
    path   = plant(tmp_path, "a", 100, age=30)
    monkeypatch.setattr(Path, "is_file", lambda self: False)
    monkeypatch.setattr(Path, "read_bytes", opened.append)

    assert ImageCache(tmp_path).read(path) is None
    assert not opened
    assert prune_folder(tmp_path, 0) == 0
    assert path.exists()


@pytest.mark.parametrize("inside", [True, False])
def test_a_linked_file_is_read_only_within_the_folder(tmp_path, monkeypatch, inside):
    folder = tmp_path / "cache"
    path   = plant(folder, "a", 100, age=30)
    target = (folder if inside else tmp_path) / "target"
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == path)
    resolve = Path.resolve
    monkeypatch.setattr(
        Path, "resolve", lambda self: target if self == path else resolve(self),
    )
    cache = ImageCache(folder)

    assert cache.read(path) == (b"x" * 100 if inside else None)


@pytest.mark.parametrize("name", ["stat", "unlink", "read_bytes"])
def test_a_cached_file_is_only_touched_under_the_lock(tmp_path, monkeypatch, name):
    held: list[bool] = []
    path     = plant(tmp_path, "a", 100, age=30)
    original = getattr(Path, name)

    def watched(self: Path, *args: object, **kwargs: object) -> object:
        if self == path:
            held.append(FILE_LOCK.locked())
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, name, watched)
    cache = ImageCache(tmp_path, timedelta(hours=1))
    assert cache.read(cache.path_for(f"https://{IMAGE_HOST}/pokemon/a/large"))
    prune_folder(tmp_path, 0)

    assert held and all(held)


def test_a_file_is_replaced_under_the_lock(tmp_path, monkeypatch):
    held: list[bool] = []
    replace = os.replace

    def watched(source: Path, target: Path) -> None:
        held.append(FILE_LOCK.locked())
        replace(source, target)

    monkeypatch.setattr(os, "replace", watched)
    write_atomic(tmp_path / "large", PNG)

    assert held == [True]


async def test_a_failed_write_nobody_waits_for_is_not_reported(
    tmp_path, monkeypatch, caplog,
):
    def failing(*args: object) -> None:
        started.set()
        time.sleep(0.1)
        raise OSError("no space")

    started = threading.Event()
    task    = asyncio.create_task(run_file_work(failing))
    await asyncio.to_thread(started.wait, 5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    del task
    # The loop lets go of the finished work on its next turn.
    await asyncio.sleep(0)
    gc.collect()

    assert not caplog.records
