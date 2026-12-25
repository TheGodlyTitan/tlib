"""The public image client: a URL in, bytes or a file out."""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

from scrydex.config import ImagesConfig

from .cache import write_atomic, ImageCache
from .session import ImageSession
from .url import check_url

if TYPE_CHECKING:
    from endpoint import AsyncTransport
    from pydantic import HttpUrl


__all__ = (
    "ImageClient",
)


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
        What sends the requests, for tests. `None` uses Endpoint's own.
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

    async def get_bytes(self, url: str | HttpUrl) -> bytes:
        """Return the image bytes, using a fresh cached copy when available.

        Raises
        ------
        `ImageError`
            If the URL is not a Scrydex image URL, or the host answered with
            a failure, with something that is not an image or is too large,
            or with a redirect to another host.
        `ConnectionFailedError`
            If the connection is lost before the whole image arrives.
        `LibraryError`
            If a fetch is needed and the client is closed.
        """
        url = str(url)

        if self._cache is None:
            check_url(url)
            return await self._session.fetch(url)

        path = self._cache.path_for(url)

        if not self._pruned:
            # Set first, so a second task does not start another walk.
            self._pruned = True
            await self.prune()

        cached = self._cache.read(path)
        if cached is not None:
            return cached

        data = await self._session.fetch(url)
        write_atomic(path, data)
        return data

    async def download(self, url: str | HttpUrl, path: str | Path) -> Path:
        """Write one image to a file and return its path.

        Missing parent folders are made and an existing file is replaced. A
        failure never leaves a truncated image.

        Raises
        ------
        `ImageError`
            On the same terms as `get_bytes`, as are the other errors.
        """
        data = await self.get_bytes(url)

        path = Path(path)
        write_atomic(path, data)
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
