"""The image client, and the folder it caches into.

The API hands out image URLs; this is what turns one into bytes on disk,
and what keeps it from being downloaded twice. The cache path is the
URL's path after the host, verbatim, so the filesystem is the whole
index: existence answers the hit, `st_mtime` answers the TTL, and
`st_size` answers the byte cap. There is no `scrydex_images` table, and
deleting the folder is a complete flush.

Beside the strata rather than in them: it may import `config/`, `lib/`
and `errors.py`, it imports no namespace and no model, and the only
things that import it are `core/client.py` and the root facade, which
re-exports `ImageClient`. It holds the one `httpx.AsyncClient` outside
`api/`, for downloads that cost no credits and need no credentials ---
see ``docs/architecture.md``.
"""
from __future__ import annotations

from urllib.parse import urlsplit
from typing import TYPE_CHECKING
from pathlib import Path
import asyncio
import secrets
import time
import os

import httpx

from .config import ImagesConfig
from .errors import ImageError

if TYPE_CHECKING:
    from pydantic import HttpUrl


__all__ = (
    "ImageClient",
)


IMAGE_HOST = "images.scrydex.com"
"""The one host this client will fetch from, and the one it will cache."""

IMAGE_SCHEME = "https"
"""The one scheme this client will fetch over."""

URL_SEGMENTS = 3
"""Every image URL path is exactly ``{tcg}/{id}/{variant}``."""

PART_SUFFIX = ".part"
"""Suffix of a write in progress. Never a cache hit, never counted."""

PART_MAX_AGE = 3600.0
"""Seconds before `prune` treats a `.part` file as abandoned. Younger ones
may belong to a write still in flight, so they are left alone."""


def write_atomic(path: Path, data: bytes) -> None:
    """Write a file atomically.

    The bytes go to a ``.part`` file beside the target, which is then
    moved into place with `os.replace`, atomic on one filesystem. A crash
    mid-write leaves at most a stray ``.part`` file, which `prune` clears.

    Parameters
    ----------
    path : `Path`
        The file to write. Missing parent directories are created.
    data : `bytes`
        The contents.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{secrets.token_hex(4)}{PART_SUFFIX}")
    try:
        part.write_bytes(data)
        os.replace(part, path)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def prune_folder(directory: Path, cap: int) -> int:
    """Delete the oldest downloads until a folder fits under a byte cap.

    Blocking: `ImageClient.prune` runs it in a worker thread. Order is by
    `st_mtime`, which is when a file was downloaded, not when it was last
    read, so this is oldest-download-first, not least-recently-used.
    Abandoned ``.part`` files are deleted first and never counted.

    Parameters
    ----------
    directory : `Path`
        The cache folder.
    cap : `int`
        The most bytes the folder may hold afterwards.

    Returns
    -------
    `int`
        How many files were deleted, abandoned ``.part`` files included.
    """
    if not directory.is_dir():
        return 0

    deleted = 0
    now     = time.time()
    files: list[tuple[float, int, Path]] = []
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        stat = path.stat()
        if path.name.endswith(PART_SUFFIX):
            # A young one may be a write still in flight; leave it.
            if now - stat.st_mtime >= PART_MAX_AGE:
                path.unlink(missing_ok=True)
                deleted += 1
            continue
        files.append((stat.st_mtime, stat.st_size, path))

    files.sort(key=lambda entry: entry[0])
    total = sum(size for _, size, _ in files)
    for _, size, path in files:
        if total <= cap:
            break
        path.unlink(missing_ok=True)
        total -= size
        deleted += 1

    return deleted


class ImageClient:
    """Image downloads with an optional filesystem cache.

    The cache path is the URL's path after the host, verbatim, so
    ``.../gundam/EB01-001/large`` is cached at
    ``<directory>/gundam/EB01-001/large``. The filesystem is the whole
    index: existence answers the hit, `st_mtime` answers the TTL, and
    `st_size` answers the byte cap. Card art and expansion art are both
    passed as URLs; the client never needs to know which it was given.

    Its own `httpx.AsyncClient`, not `ScrydexHTTP`: images are served
    from another host, cost no credits, and have no business being sent
    an account's credentials.

    Parameters
    ----------
    config : `ImagesConfig` | `None`
        Cache and transport settings. `None` takes every default.
    transport : `httpx.AsyncBaseTransport` | `None`
        An alternative transport, so a scripted one can answer without
        reassigning the session. `None` uses httpx's own.
    """

    def __init__(
        self,
        config: ImagesConfig | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config or ImagesConfig()
        # Resolved once: every containment check below compares against
        # it, and `Path.resolve` is a syscall. `None` is the cache turned
        # off, which is what every check below reads.
        self._directory = (
            self._config.resolve_directory().expanduser().resolve()
            if self._config.enabled
            else None
        )
        # The byte cap is enforced once before the first fetch. It cannot
        # run in `__init__`: `BaseClient.images` builds this client inside
        # a synchronous `cached_property`, which cannot await.
        self._pruned = False
        timeout      = self._config.timeout
        self._session = httpx.AsyncClient(
            timeout   = timeout,
            transport = transport,
            headers   = {"Accept": "image/*"},
        )

    # ── Public ───────────────────────────────────────────────────────────────

    async def get_bytes(self, url: str | HttpUrl) -> bytes:
        """Return the image bytes, using a fresh cached copy when available.

        Parameters
        ----------
        url : `str` | `HttpUrl`
            The image URL: ``https``, on `IMAGE_HOST`, with a path of
            exactly ``{tcg}/{id}/{variant}``.

        Returns
        -------
        `bytes`
            The image file's contents, as the host sent them.

        Raises
        ------
        `ImageError`
            If the URL is not a Scrydex image URL, or the host answered
            with a failure or with something that is not an image.
        """
        url = str(url)

        # No cache configured: there is nothing to look in and nothing
        # to write, so this is the whole call. The URL is still checked,
        # so a foreign host is refused with or without a cache.
        if self._directory is None:
            self._check_url(url)
            return await self._fetch(url)

        path = self._cache_path(url)

        if not self._pruned:
            # Flag first, so a second coroutine arriving during the walk
            # does not start another one.
            self._pruned = True
            await self.prune()

        cached = self._read_cache(path)
        if cached is not None:
            return cached

        data = await self._fetch(url)
        self._write_cache(path, data)
        return data

    async def download(self, url: str | HttpUrl, path: str | Path) -> Path:
        """Write one image to a file and return where it went.

        Any missing parent directories are created, and an existing file
        at that path is replaced. The write is atomic: a failure never
        leaves a truncated image at ``path``. The extension is the
        caller's to choose; the SDK stores what the host sent and renames
        nothing.

        Parameters
        ----------
        url : `str` | `HttpUrl`
            The image URL, on the same terms as `get_bytes`.
        path : `str` | `Path`
            Where to write it.

        Returns
        -------
        `Path`
            The path written to.

        Raises
        ------
        `ImageError`
            On the same terms as `get_bytes`.
        """
        data = await self.get_bytes(url)

        path = Path(path)
        write_atomic(path, data)
        return path

    async def prune(self, max_bytes: int | None = None) -> int:
        """Delete the oldest downloads until the folder fits.

        Also deletes abandoned ``.part`` files. The folder walk runs in a
        worker thread so a large cache does not block the event loop.

        Parameters
        ----------
        max_bytes : `int` | `None`
            The cap to apply. `None` uses `ImagesConfig.max_cache_bytes`,
            and prunes nothing when that is `None` too.

        Returns
        -------
        `int`
            How many files were deleted.
        """
        cap = self._config.max_cache_bytes if max_bytes is None else max_bytes
        if cap is None or self._directory is None:
            return 0

        return await asyncio.to_thread(prune_folder, self._directory, cap)

    async def aclose(self) -> None:
        """Close the image session."""
        await self._session.aclose()

    # ── Private ──────────────────────────────────────────────────────────────

    def _check_url(self, url: str) -> list[str]:
        """Validate a Scrydex image URL and return its path segments.

        Parameters
        ----------
        url : `str`
            The image URL.

        Returns
        -------
        `list[str]`
            The path's ``{tcg}``, ``{id}`` and ``{variant}`` segments.

        Raises
        ------
        `ImageError`
            If the scheme is not ``https``, the host is not `IMAGE_HOST`,
            or the path is not exactly three plain segments.
        """
        parts = urlsplit(url)
        if parts.scheme != IMAGE_SCHEME:
            raise ImageError(
                f"not a Scrydex image URL: expected {IMAGE_SCHEME}, "
                f"got {parts.scheme or "(none)"}",
                url=url,
            )
        if parts.hostname != IMAGE_HOST:
            raise ImageError(
                f"not a Scrydex image URL: expected host {IMAGE_HOST}, "
                f"got {parts.hostname or "(none)"}",
                url=url,
            )

        segments = [segment for segment in parts.path.split("/") if segment]
        # Exactly three: a shorter URL such as `/gundam/EB01-001` would
        # need a *file* where `EB01-001/` must be a *folder*. If the CDN
        # ever changes shape, this fails loudly instead of mis-filing.
        if len(segments) != URL_SEGMENTS or any(
            segment in {".", ".."} or segment.endswith(PART_SUFFIX)
            for segment in segments
        ):
            raise ImageError(
                f"image URL path is not {{tcg}}/{{id}}/{{variant}}: {url}",
                url=url,
            )

        return segments

    def _cache_path(self, url: str) -> Path:
        """Return where one image URL is cached.

        A pure function of the URL and the configured directory, and the
        one place the URL is treated as untrusted: it names a path that
        is about to be written to.

        Parameters
        ----------
        url : `str`
            The image URL.

        Returns
        -------
        `Path`
            The absolute path, whose parents may not exist yet.

        Raises
        ------
        `ImageError`
            If `_check_url` refuses the URL, or it names a path that
            leaves the cache directory.
        """
        assert self._directory is not None

        segments = self._check_url(url)
        path     = (self._directory / Path(*segments)).resolve()
        # Belt and braces: `_check_url` already refuses the obvious
        # traversal, and this refuses whatever it did not think of,
        # symlinked parents included.
        if not path.is_relative_to(self._directory):
            raise ImageError(
                f"image URL resolves outside the cache directory: {url}",
                url=url,
            )

        return path

    def _read_cache(self, path: Path) -> bytes | None:
        """Return a cached image's bytes, if one is there and fresh.

        Parameters
        ----------
        path : `Path`
            The cache path, from `_cache_path`.

        Returns
        -------
        `bytes` | `None`
            The contents, or `None` on a miss or an expired file.
        """
        if not path.is_file():
            return None

        ttl = self._config.ttl
        if ttl is not None and ttl.total_seconds() > 0:
            age = time.time() - path.stat().st_mtime
            if age >= ttl.total_seconds():
                return None

        return path.read_bytes()

    def _write_cache(self, path: Path, data: bytes) -> None:
        """Write one image into the cache, atomically.

        Two coroutines fetching the same URL at once both write; the
        second `os.replace` overwrites the first with identical bytes.
        Wasted bandwidth, not corruption, so there is no per-URL lock.

        Parameters
        ----------
        path : `Path`
            The cache path, from `_cache_path`.
        data : `bytes`
            The bytes to store, exactly as the host sent them.
        """
        write_atomic(path, data)

    async def _fetch(self, url: str) -> bytes:
        """Request one image and return its bytes.

        Parameters
        ----------
        url : `str`
            The image URL.

        Returns
        -------
        `bytes`
            The response body.

        Raises
        ------
        `ImageError`
            If the host answered with a failure status, or with a body
            that is not an image.
        """
        response = await self._session.get(url, follow_redirects=True)

        if response.status_code != httpx.codes.OK:
            raise ImageError(
                f"image host answered {response.status_code} for {url}",
                url=url,
                status_code=response.status_code,
            )

        content_type = response.headers.get("content-type", "")
        if not content_type.startswith("image/"):
            raise ImageError(
                f"image host answered {content_type or "(no content type)"} "
                f"for {url}, which is not an image",
                url=url,
                status_code=response.status_code,
            )

        return response.content
