"""
Playground sketch for `src/scrydex/images.py`.

Self-contained and runnable with no API key and no network: everything the
real module would import from elsewhere in the SDK is either imported from
where it already lives or stubbed here with a comment saying where it goes.

Run it to exercise the design. Nine checks, all offline, on
`httpx.MockTransport`:

    PYTHONPATH=src python .local/v5/image-client/sketch.py
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
from pathlib import Path
import asyncio
import secrets
import time
import os

import httpx
from pydantic import Field, NonNegativeInt

# These four already exist and are imported from where they are.
from scrydex.config import ConfigModel, TTL, Seconds, default_cache_dir
from scrydex.lib import ScrydexEnum
from scrydex.errors import ScrydexException

if TYPE_CHECKING:
    from pydantic import HttpUrl


__all__ = (
    "ImageSize",
    "ImageError",
    "ImagesConfig",
    "ImageClient",
)


IMAGE_HOST = "images.scrydex.com"
"""The one host this client will fetch from, and the one it will cache."""

IMAGE_SCHEME = "https"
"""The one scheme this client will fetch over."""

URL_SEGMENTS = 3
"""Every image URL path is exactly ``{domain}/{id}/{variant}``."""

DEFAULT_IMAGE_DIR = "images"
"""The folder name the image cache takes inside the per-user cache dir."""

PART_SUFFIX = ".part"
"""Suffix of a write in progress. Never a cache hit, never counted."""

PART_MAX_AGE = 3600.0
"""Seconds before `prune` treats a `.part` file as abandoned. Younger ones
may belong to a write still in flight, so they are left alone."""


# ———— Goes to `lib/common/image_size.py`, beside `ImageType` ——————————————

class ImageSize(ScrydexEnum):
    """Which rendered size of an image to read."""

    SMALL	= "small"
    MEDIUM	= "medium"
    LARGE	= "large"


# ———— Goes to `errors.py` —————————————————————————————————————————————————

class ImageError(ScrydexException):
    """Raised when an image could not be fetched, or its URL refused.

    Not an `APIError`: the metered API was not involved, so a caller
    catching `APIError` to account for what a run cost would be wrong to
    catch this one. A request that never completed at all arrives as the
    underlying `httpx` exception instead, unwrapped.

    Parameters
    ----------
    message : `str`
        What went wrong.
    url : `str`
        The image URL it went wrong for.
    status_code : `int` | `None`
        The status the image host answered with, where there was one.
        `None` on a URL refused before anything was sent.
    """

    def __init__(
        self,
        message: str,
        *,
        url: str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.url = url
        self.status_code = status_code


# ———— Goes to `config/images.py`, and `default_image_dir` to `config/utils.py`

def default_image_dir() -> Path:
    """Return the folder the image cache defaults into.

    Returns
    -------
    `Path`
        ``images`` inside the per-user cache directory, beside
        ``scrydex.db``. Not created here; the client makes it on the
        first write.
    """
    return default_cache_dir() / DEFAULT_IMAGE_DIR


class ImagesConfig(ConfigModel):
    """
    Downloading and caching the images the API serves URLs for.

    Attributes
    ----------
    directory : `Path` | `None`
        Where downloaded images are cached. Three states, and the
        difference between the last two is whether the key is given at
        all: left out entirely gives ``images`` in the per-user cache
        directory; a path gives that folder; `None` gives no disk cache,
        and every call downloads again.
    ttl : `TTL` | `None`
        How long a cached image is trusted before it is fetched again.
        `None`, the default, means forever, and so does `0`. Card art
        does not change, and an expansion that reprints art gets a new
        ID.
    max_cache_bytes : `NonNegativeInt` | `None`
        A cap in bytes on the image folder. `None`, the default, is no
        cap. When set, the oldest downloads are removed first, once
        before the client's first fetch and again whenever
        `ImageClient.prune` is called.
    timeout : `Seconds`
        Seconds to wait for one image. Separate from ``http.timeout``
        because an image is far larger than an API page. Defaults to
        30.0.
    """

    # A `default_factory` rather than a plain default: it runs only when
    # the key is absent, which is what tells "left out" apart from an
    # explicit `directory=None` asking for no cache at all.
    directory:       Path | None           = Field(
        default_factory=default_image_dir
    )
    ttl:             TTL | None            = None
    max_cache_bytes: NonNegativeInt | None = None
    timeout:         Seconds               = 30.0


# ———— Goes to `src/scrydex/images.py` —————————————————————————————————————

def write_atomic(path: Path, data: bytes) -> None:
    """Write a file so it is either absent or complete, never partial.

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
    now = time.time()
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
    """Fetches Scrydex image URLs, through a folder that mirrors them.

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
        # it, and `Path.resolve` is a syscall.
        self._directory = (
            self._config.directory.expanduser().resolve()
            if self._config.directory is not None
            else None
        )
        # The byte cap is enforced once before the first fetch. It cannot
        # run in `__init__`: `BaseClient.images` builds this client inside
        # a synchronous `cached_property`, which cannot await.
        self._pruned = False
        self._session = httpx.AsyncClient(
            timeout   = self._config.timeout,
            transport = transport,
            headers   = {"Accept": "image/*"},
        )

    # Public

    async def get_bytes(self, url: str | HttpUrl) -> bytes:
        """Return one image's bytes, from the cache where it is there.

        Parameters
        ----------
        url : `str` | `HttpUrl`
            The image URL: ``https``, on `IMAGE_HOST`, with a path of
            exactly ``{domain}/{id}/{variant}``.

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

    # Private

    def _check_url(self, url: str) -> list[str]:
        """Refuse anything that is not a Scrydex image URL.

        Parameters
        ----------
        url : `str`
            The image URL.

        Returns
        -------
        `list[str]`
            The path's ``{domain}``, ``{id}`` and ``{variant}`` segments.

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
                f"got {parts.scheme or '(none)'}",
                url=url,
            )
        if parts.hostname != IMAGE_HOST:
            raise ImageError(
                f"not a Scrydex image URL: expected host {IMAGE_HOST}, "
                f"got {parts.hostname or '(none)'}",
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
                f"image URL path is not {{domain}}/{{id}}/{{variant}}: {url}",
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
        path = (self._directory / Path(*segments)).resolve()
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
                f"image host answered {content_type or '(no content type)'} "
                f"for {url}, which is not an image",
                url=url,
                status_code=response.status_code,
            )

        return response.content


# ———— Checks (runnable, no key and no network) ————————————————————————————

PNG = b"\x89PNG\r\n\x1a\n" + b"sketch"
"""A plausible image body, so the content-type check has something real."""

URL = f"https://{IMAGE_HOST}/pokemon/me1-1/large"


def image_handler(sent: list[str]):
    """A transport handler that answers every request with `PNG`."""
    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return httpx.Response(200, content=PNG, headers={
            "content-type": "image/png",
        })
    return handler


def _check_cache_paths() -> None:
    """`_cache_path` over the URL shapes the API serves, and the refusals."""
    client = ImageClient(ImagesConfig(directory="/tmp/sketch-images"))
    root = Path("/tmp/sketch-images").resolve()

    # Card art and expansion art alike: three segments, filed verbatim.
    cases = {
        f"https://{IMAGE_HOST}/gundam/EB01-001/large":     "gundam/EB01-001/large",
        f"https://{IMAGE_HOST}/gundam/EB01-logo/logo":     "gundam/EB01-logo/logo",
        f"https://{IMAGE_HOST}/gundam/EB01-symbol/symbol": "gundam/EB01-symbol/symbol",
        f"https://{IMAGE_HOST}/pokemon/me1-1/small":       "pokemon/me1-1/small",
    }
    for url, expected in cases.items():
        assert client._cache_path(url) == root / expected, url

    refused = (
        "https://evil.example.com/pokemon/me1-1/small",     # wrong host
        f"http://{IMAGE_HOST}/pokemon/me1-1/small",         # not https
        f"https://{IMAGE_HOST}/gundam/EB01-001",            # two segments
        f"https://{IMAGE_HOST}/gundam/EB01-001/large/x",    # four segments
        f"https://{IMAGE_HOST}/../../etc/passwd",           # traversal
        f"https://{IMAGE_HOST}/pokemon/../small",           # traversal, 3 segs
        f"https://{IMAGE_HOST}/pokemon/me1-1/x.part",       # spoofs a write
        f"https://{IMAGE_HOST}/",                           # no path
        f"https://{IMAGE_HOST}",                            # no path at all
    )
    for url in refused:
        try:
            client._cache_path(url)
        except ImageError:
            continue
        raise AssertionError(f"should have been refused: {url}")


async def _check_fetch_and_cache(tmp: Path) -> None:
    """One download, then a second call that does not reach the host."""
    sent: list[str] = []
    client = ImageClient(
        ImagesConfig(directory=tmp),
        transport=httpx.MockTransport(image_handler(sent)),
    )
    try:
        assert await client.get_bytes(URL) == PNG
        assert (tmp / "pokemon/me1-1/large").read_bytes() == PNG
        assert len(sent) == 1

        # Second call is a cache hit, so the host is not asked again.
        assert await client.get_bytes(URL) == PNG
        assert len(sent) == 1

        # `download` names its own path, and the cache is still one file.
        out = await client.download(URL, tmp / "out" / "me1-1.png")
        assert out.read_bytes() == PNG
        assert len(sent) == 1

        # No `.part` files left behind by any of it.
        assert not list(tmp.rglob(f"*{PART_SUFFIX}"))
    finally:
        await client.aclose()


async def _check_failures(tmp: Path) -> None:
    """A 404, and a 200 that is secretly JSON."""
    def not_found(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    def json_body(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"error": "nope"})

    for handler, status in ((not_found, 404), (json_body, 200)):
        client = ImageClient(
            ImagesConfig(directory=tmp),
            transport=httpx.MockTransport(handler),
        )
        try:
            await client.get_bytes(URL)
        except ImageError as error:
            assert error.status_code == status
            assert error.url == URL
        else:
            raise AssertionError(f"{handler.__name__} should have raised")
        finally:
            await client.aclose()

    # Nothing failed its way into the cache.
    assert not list(tmp.rglob("*"))


async def _check_no_cache(tmp: Path) -> None:
    """`directory=None` downloads every time, writes nothing, still checks."""
    sent: list[str] = []
    client = ImageClient(
        ImagesConfig(directory=None),
        transport=httpx.MockTransport(image_handler(sent)),
    )
    try:
        await client.get_bytes(URL)
        await client.get_bytes(URL)
        assert len(sent) == 2
        assert not list(tmp.rglob("*"))

        # A foreign host is refused even with no cache to protect.
        try:
            await client.get_bytes("https://evil.example.com/pokemon/me1-1/small")
        except ImageError:
            pass
        else:
            raise AssertionError("foreign host should be refused without a cache")
        assert len(sent) == 2
    finally:
        await client.aclose()


async def _check_atomic_write(tmp: Path) -> None:
    """A write that dies before the rename leaves no cache entry at all."""
    sent: list[str] = []
    client = ImageClient(
        ImagesConfig(directory=tmp),
        transport=httpx.MockTransport(image_handler(sent)),
    )
    real_replace = os.replace

    def crash(*args, **kwargs):
        raise OSError("disk pulled mid-write")

    try:
        os.replace = crash
        try:
            await client.get_bytes(URL)
        except OSError:
            pass
        else:
            raise AssertionError("the simulated crash should have surfaced")
        finally:
            os.replace = real_replace

        # Neither the cache file nor its `.part` survived.
        assert not (tmp / "pokemon/me1-1/large").exists()
        assert not list(tmp.rglob(f"*{PART_SUFFIX}"))

        # A `.part` left by a hard crash is never mistaken for a hit.
        stray = tmp / "pokemon/me1-1" / f"large.dead{PART_SUFFIX}"
        stray.write_bytes(PNG[:4])
        assert await client.get_bytes(URL) == PNG
        assert len(sent) == 2, "the next call should have fetched again"
    finally:
        await client.aclose()


async def _check_ttl(tmp: Path) -> None:
    """An expired file is a miss; a fresh one is a hit."""
    from datetime import timedelta

    sent: list[str] = []
    client = ImageClient(
        ImagesConfig(directory=tmp, ttl=timedelta(seconds=60)),
        transport=httpx.MockTransport(image_handler(sent)),
    )
    try:
        await client.get_bytes(URL)
        await client.get_bytes(URL)
        assert len(sent) == 1, "a fresh file should be a hit"

        # Age it past the TTL rather than waiting for it.
        cached = tmp / "pokemon/me1-1/large"
        old = time.time() - 3600
        os.utime(cached, (old, old))

        await client.get_bytes(URL)
        assert len(sent) == 2, "an expired file should be a miss"
    finally:
        await client.aclose()


def plant(tmp: Path, name: str, size: int, age: float) -> Path:
    """Write a fake cached file of `size` bytes, `age` seconds old."""
    path = tmp / "pokemon" / name / "large"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    stamp = time.time() - age
    os.utime(path, (stamp, stamp))
    return path


async def _check_prune(tmp: Path) -> None:
    """The cap takes the oldest download first; `.part` files by age."""
    a = plant(tmp, "a", 100, age=30)
    b = plant(tmp, "b", 100, age=20)
    c = plant(tmp, "c", 100, age=10)

    old_part = tmp / "pokemon/a" / f"large.old{PART_SUFFIX}"
    old_part.write_bytes(b"x" * 50)
    stamp = time.time() - PART_MAX_AGE - 1
    os.utime(old_part, (stamp, stamp))
    new_part = tmp / "pokemon/b" / f"large.new{PART_SUFFIX}"
    new_part.write_bytes(b"x" * 50)

    pruner = ImageClient(ImagesConfig(directory=tmp))
    try:
        deleted = await pruner.prune(max_bytes=250)
        assert deleted == 2, deleted                # one old .part, one image
        assert not a.exists() and b.exists() and c.exists()
        assert not old_part.exists(), "abandoned .part should go"
        assert new_part.exists(), "a young .part may be in flight"
    finally:
        await pruner.aclose()


async def _check_first_prune(tmp: Path) -> None:
    """The byte cap runs once, before the first fetch, and not again."""
    plant(tmp, "a", 100, age=30)
    plant(tmp, "b", 100, age=20)

    sent: list[str] = []
    client = ImageClient(
        ImagesConfig(directory=tmp, max_cache_bytes=150),
        transport=httpx.MockTransport(image_handler(sent)),
    )
    calls = 0
    real_prune = client.prune

    async def counting_prune(max_bytes: int | None = None) -> int:
        nonlocal calls
        calls += 1
        return await real_prune(max_bytes)

    client.prune = counting_prune
    try:
        await client.get_bytes(URL)
        assert calls == 1
        assert not (tmp / "pokemon/a/large").exists(), "oldest should be gone"

        await client.get_bytes(URL)
        await client.download(URL, tmp / "out.png")
        assert calls == 1, "prune should run once per client, not per fetch"
    finally:
        await client.aclose()


def demo() -> None:
    """Run every check against a throwaway directory."""
    import tempfile

    _check_cache_paths()
    print("ok  _check_cache_paths")

    async def main() -> None:
        for check in (
            _check_fetch_and_cache,
            _check_failures,
            _check_no_cache,
            _check_atomic_write,
            _check_ttl,
            _check_prune,
            _check_first_prune,
        ):
            with tempfile.TemporaryDirectory() as name:
                await check(Path(name))
            print(f"ok  {check.__name__}")

    asyncio.run(main())


if __name__ == "__main__":
    demo()