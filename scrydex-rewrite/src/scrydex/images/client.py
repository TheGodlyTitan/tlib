"""The public image client: a URL in, bytes or a file out."""
from __future__ import annotations
from typing import TYPE_CHECKING
from collections import deque
from pathlib import Path
from weakref import WeakValueDictionary
import logging

from scrydex.config import ImagesConfig
from scrydex.utils import SharedCalls

from .cache import run_file_work, write_atomic, ImageCache
from .session import ImageSession
from .url import check_url

if TYPE_CHECKING:
    from endpoint import AsyncTransport
    from pydantic import HttpUrl


__all__ = (
    "ImageClient",
)


LOG = logging.getLogger(__name__)


class ImageClient:
    """Image downloads with an optional filesystem cache.

    A URL is ``https`` on the image host, with a path of
    ``{tcg}/{id}/{variant}``, and is cached at that path. Card art and
    expansion art are passed alike.

    Parameters
    ----------
    config : `ImagesConfig` | `None`
        Cache and transport settings. `None` takes every default.
    transport : `AsyncTransport` | `None`
        What sends the requests, for tests, and is left open for the caller
        to close. `None` uses Endpoint's own.
    """

    def __init__(
        self,
        config: ImagesConfig | None = None,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        self._config = config or ImagesConfig()
        self._cache  = (
            ImageCache(self._config.resolve_directory(), self._config.ttl)
            if self._config.enabled
            else None
        )
        self._session = ImageSession(self._config.timeout, transport=transport)
        # The cap is applied before the first fetch, which `__init__` cannot
        # await.
        self._pruned = False
        self._calls  = SharedCalls()
        # The bytes of each image, for as long as a task is asking for it.
        self._held   = WeakValueDictionary[str, deque[bytes]]()

    async def get_bytes(self, url: str | HttpUrl) -> bytes:
        """Return the image bytes, using a fresh cached copy when available.

        Tasks that ask for one image at the same time share one download. An
        image that cannot be cached is returned all the same, with a warning
        in the log.

        Raises
        ------
        `ImageError`
            If the URL is not a Scrydex image URL, or the host answered with
            a failure, with something that is not an image, is empty,
            compressed or too large, or with a redirect to another host.
        `ConnectionFailedError`
            If the connection is lost, or `ImagesConfig.timeout` passes,
            before the whole image arrives.
        `LibraryError`
            If a fetch is needed and the client is closed, or closes before
            the fetch ends.
        """
        url = str(url)

        cache = self._cache
        path  = None
        if cache is None:
            check_url(url)
        else:
            path = cache.path_for(url)
            if not self._pruned:
                # Set first, so a second task does not start another walk.
                self._pruned = True
                await self.prune()

        key  = url if path is None else str(path)
        held = self._held.setdefault(key, deque(maxlen=1))

        async def find() -> bytes | None:
            if held:
                return held[0]
            if cache is None or path is None:
                return None
            return await run_file_work(cache.read, path)

        async def fetch() -> bytes:
            data = await self._session.fetch(url)
            if cache is not None and path is not None:
                try:
                    await run_file_work(cache.write, path, data)
                except OSError as exc:
                    # As text: a handler that keeps the error would keep the
                    # image with it.
                    LOG.warning("%s was not cached: %s", url, str(exc))
            held.append(data)
            return data

        return await self._calls.run(key, find, fetch)

    async def download(self, url: str | HttpUrl, path: str | Path) -> Path:
        """Write one image to a file and return its path.

        Missing parent folders are made and an existing file is replaced. A
        failure never leaves a truncated image.

        Raises
        ------
        `ImageError`
            On the same terms as `get_bytes`, as are the other errors.
        `OSError`
            If `path` cannot be written.
        """
        data = await self.get_bytes(url)

        path = Path(path)
        await run_file_work(write_atomic, path, data)
        return path

    async def prune(self, max_bytes: int | None = None) -> int:
        """Delete the oldest downloads until the folder fits.

        Also deletes abandoned ``.part`` files.

        Parameters
        ----------
        max_bytes : `int` | `None`
            The cap to apply. `None` uses `ImagesConfig.max_cache_bytes`, and
            prunes nothing when that is `None` too.

        Returns
        -------
        `int`
            How many files were deleted.
        """
        cap = self._config.max_cache_bytes if max_bytes is None else max_bytes
        if cap is None or self._cache is None:
            return 0

        return await self._cache.prune(cap)

    async def aclose(self) -> None:
        """Close the image session."""
        await self._session.close()
