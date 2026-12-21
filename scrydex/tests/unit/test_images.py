"""The image client, offline: no key, no network, and a real folder.

Every test answers through `httpx.MockTransport` and caches into
`tmp_path`, so what is asserted is the whole of the caching logic ---
the path a URL is filed at, the hit that follows a miss, the refusals,
and the writes that are either complete or absent.

Expiry and age are set with `os.utime` rather than waited for: the TTL
and the prune order both read `st_mtime`, so a file's age is something
a test states rather than something it sleeps through.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
import time
import os

import httpx
import pytest

from scrydex.config import ImagesConfig
from scrydex.errors import ImageError
from scrydex.images import (
    PART_MAX_AGE,
    PART_SUFFIX,
    ImageClient,
    IMAGE_HOST,
)


PNG = b"\x89PNG\r\n\x1a\n" + b"unit"
"""A plausible image body, so the content-type check has something real."""

URL = f"https://{IMAGE_HOST}/pokemon/me1-1/large"

# Every URL shape the API serves, and every one the client refuses. The
# expected path is the URL's own path after the host, verbatim; `None`
# is a URL that never reaches the filesystem at all.
CACHE_PATHS = (
    (f"https://{IMAGE_HOST}/gundam/EB01-001/large",     "gundam/EB01-001/large"),
    (f"https://{IMAGE_HOST}/gundam/EB01-logo/logo",     "gundam/EB01-logo/logo"),
    (f"https://{IMAGE_HOST}/gundam/EB01-symbol/symbol", "gundam/EB01-symbol/symbol"),
    (f"https://{IMAGE_HOST}/pokemon/me1-1/small",       "pokemon/me1-1/small"),
    ("https://evil.example.com/pokemon/me1-1/small",    None),  # wrong host
    (f"http://{IMAGE_HOST}/pokemon/me1-1/small",        None),  # not https
    (f"https://{IMAGE_HOST}/gundam/EB01-001",           None),  # two segments
    (f"https://{IMAGE_HOST}/gundam/EB01-001/large/x",   None),  # four segments
    (f"https://{IMAGE_HOST}/../../etc/passwd",          None),  # traversal
    (f"https://{IMAGE_HOST}/pokemon/../small",          None),  # traversal, 3
    (f"https://{IMAGE_HOST}/pokemon/me1-1/x.part",      None),  # spoofs a write
    (f"https://{IMAGE_HOST}/",                          None),  # no path
    (f"https://{IMAGE_HOST}",                           None),  # no path at all
)


def image_handler(sent: list[str]):
    """Return a mock response handler that records URLs in `sent`."""

    def handler(request: httpx.Request) -> httpx.Response:
        """Record the requested URL and return `PNG`."""
        sent.append(str(request.url))
        return httpx.Response(
            200,
            content=PNG,
            headers={"content-type": "image/png"},
        )

    return handler


def client(tmp_path: Path | None, sent: list[str], **overrides) -> ImageClient:
    """Build a mock image client that records requested URLs in `sent`.

    Parameters
    ----------
    tmp_path : `Path` | `None`
        The cache directory. `None` disables caching.
    """
    if tmp_path is None:
        config = ImagesConfig(enabled=False, **overrides)
    else:
        config = ImagesConfig(directory=tmp_path, **overrides)
    return ImageClient(
        config,
        transport=httpx.MockTransport(image_handler(sent)),
    )


def plant(tmp_path: Path, name: str, size: int, age: float) -> Path:
    """Write a mock cache entry and return its path.

    Parameters
    ----------
    size : `int`
        The file size in bytes.
    age : `float`
        Seconds to subtract from the current time for its timestamps.
    """
    path = tmp_path / "pokemon" / name / "large"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    stamp = time.time() - age
    os.utime(path, (stamp, stamp))
    return path


@pytest.mark.parametrize("url, expected", CACHE_PATHS)
def test_the_cache_path_is_the_urls_own_path(tmp_path, url, expected):
    """Mirror valid image paths and reject unsupported URLs."""
    built = ImageClient(ImagesConfig(directory=tmp_path))

    if expected is None:
        with pytest.raises(ImageError):
            built._cache_path(url)
    else:
        assert built._cache_path(url) == tmp_path.resolve() / expected


# ── Fetching And Cache Hits ──────────────────────────────────────────────────

async def test_a_download_is_cached_and_not_asked_for_twice(tmp_path):
    """Reuse one fetch for subsequent reads and an explicit download."""
    sent: list[str] = []
    built = client(tmp_path, sent)
    try:
        assert await built.get_bytes(URL) == PNG
        assert (tmp_path / "pokemon/me1-1/large").read_bytes() == PNG
        assert len(sent) == 1

        # Second call is a cache hit, so the host is not asked again.
        assert await built.get_bytes(URL) == PNG
        assert len(sent) == 1

        # `download` names its own path, and the cache is still one file.
        out = await built.download(URL, tmp_path / "out" / "me1-1.png")
        assert out.read_bytes() == PNG
        assert len(sent) == 1

        # No `.part` files left behind by any of it.
        assert not list(tmp_path.rglob(f"*{PART_SUFFIX}"))
    finally:
        await built.aclose()


async def test_a_failure_raises_and_caches_nothing(tmp_path):
    """Reject unsuccessful responses and JSON bodies without caching them."""

    def not_found(request: httpx.Request) -> httpx.Response:
        """Return a missing-image response."""
        return httpx.Response(404)

    def json_body(request: httpx.Request) -> httpx.Response:
        """Return a JSON body with a successful status."""
        return httpx.Response(200, json={"error": "nope"})

    for handler, status in ((not_found, 404), (json_body, 200)):
        built = ImageClient(
            ImagesConfig(directory=tmp_path),
            transport=httpx.MockTransport(handler),
        )
        try:
            with pytest.raises(ImageError) as raised:
                await built.get_bytes(URL)
        finally:
            await built.aclose()

        assert raised.value.status_code == status
        assert raised.value.url == URL

    # Nothing failed its way into the cache.
    assert not list(tmp_path.rglob("*"))


async def test_no_directory_downloads_every_time_and_writes_nothing(tmp_path):
    """Fetch every valid request and still validate the host with cache off."""
    sent: list[str] = []
    built = client(None, sent)
    try:
        await built.get_bytes(URL)
        await built.get_bytes(URL)
        assert len(sent) == 2
        assert not list(tmp_path.rglob("*"))

        # A foreign host is refused even with no cache to protect.
        with pytest.raises(ImageError):
            await built.get_bytes(
                "https://evil.example.com/pokemon/me1-1/small",
            )
        assert len(sent) == 2
    finally:
        await built.aclose()


async def test_a_write_that_dies_leaves_no_cache_entry(tmp_path, monkeypatch):
    """Leave the cache empty after a failed write and ignore stray parts."""
    sent: list[str] = []
    built = client(tmp_path, sent)

    def crash(*args, **kwargs):
        raise OSError("disk pulled mid-write")

    try:
        monkeypatch.setattr(os, "replace", crash)
        with pytest.raises(OSError):
            await built.get_bytes(URL)
        monkeypatch.undo()

        # Neither the cache file nor its `.part` survived.
        assert not (tmp_path / "pokemon/me1-1/large").exists()
        assert not list(tmp_path.rglob(f"*{PART_SUFFIX}"))

        # A `.part` left by a hard crash is never mistaken for a hit.
        stray = tmp_path / "pokemon/me1-1" / f"large.dead{PART_SUFFIX}"
        stray.write_bytes(PNG[:4])
        assert await built.get_bytes(URL) == PNG
        assert len(sent) == 2, "the next call should have fetched again"
    finally:
        await built.aclose()


async def test_an_expired_file_is_a_miss_and_a_fresh_one_is_a_hit(tmp_path):
    """Refetch an image once its cache entry has passed the TTL."""
    sent: list[str] = []
    built = client(tmp_path, sent, ttl=timedelta(seconds=60))
    try:
        await built.get_bytes(URL)
        await built.get_bytes(URL)
        assert len(sent) == 1, "a fresh file should be a hit"

        # Age it past the TTL rather than waiting for it.
        cached = tmp_path / "pokemon/me1-1/large"
        old    = time.time() - 3600
        os.utime(cached, (old, old))

        await built.get_bytes(URL)
        assert len(sent) == 2, "an expired file should be a miss"
    finally:
        await built.aclose()


# ── Byte Cap ─────────────────────────────────────────────────────────────────

async def test_the_cap_takes_the_oldest_download_first(tmp_path):
    """Remove the oldest image and abandoned parts, preserving young parts."""
    a = plant(tmp_path, "a", 100, age=30)
    b = plant(tmp_path, "b", 100, age=20)
    c = plant(tmp_path, "c", 100, age=10)

    old_part = tmp_path / "pokemon/a" / f"large.old{PART_SUFFIX}"
    old_part.write_bytes(b"x" * 50)
    stamp = time.time() - PART_MAX_AGE - 1
    os.utime(old_part, (stamp, stamp))
    new_part = tmp_path / "pokemon/b" / f"large.new{PART_SUFFIX}"
    new_part.write_bytes(b"x" * 50)

    pruner = ImageClient(ImagesConfig(directory=tmp_path))
    try:
        deleted = await pruner.prune(max_bytes=250)
        assert deleted == 2, deleted                # one old .part, one image
        assert not a.exists() and b.exists() and c.exists()
        assert not old_part.exists(), "abandoned .part should go"
        assert new_part.exists(), "a young .part may be in flight"
    finally:
        await pruner.aclose()


async def test_the_cap_runs_once_before_the_first_fetch(tmp_path):
    """Apply the byte cap before the first fetch and only once per client."""
    plant(tmp_path, "a", 100, age=30)
    plant(tmp_path, "b", 100, age=20)

    sent: list[str] = []
    built      = client(tmp_path, sent, max_cache_bytes=150)
    calls      = 0
    real_prune = built.prune

    async def counting_prune(max_bytes: int | None = None) -> int:
        nonlocal calls
        calls += 1
        return await real_prune(max_bytes)

    built.prune = counting_prune
    try:
        await built.get_bytes(URL)
        assert calls == 1
        assert not (tmp_path / "pokemon/a/large").exists(), (
            "the oldest download should have gone"
        )

        await built.get_bytes(URL)
        await built.download(URL, tmp_path / "out.png")
        assert calls == 1, "prune should run once per client, not per fetch"
    finally:
        await built.aclose()
