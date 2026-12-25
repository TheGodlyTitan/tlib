"""The images section: the folder image downloads are cached in."""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

from pydantic import (
    model_validator,
    NonNegativeInt,
    Field,
)

from .utils import default_image_dir
from .model import ConfigModel
from .types import (
    Seconds,
    TTL,
)

if TYPE_CHECKING:
    from typing import Self


__all__ = (
    "ImagesConfig",
)


class ImagesConfig(ConfigModel):
    """
    Downloading and caching the images the API serves URLs for.

    Attributes
    ----------
    enabled : `bool`
        Whether downloaded images are cached on disk at all. The only
        switch for the cache: `False` writes nothing and every call
        downloads again. Defaults to `True`.
    directory : `Path` | `None`
        Where downloaded images are cached, and nothing else. `None`,
        the default, gives ``images`` in the per-user cache directory;
        a path gives that folder. Turning the cache off is `enabled`,
        not a `None` here.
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

    enabled:         bool                  = Field(
        default     = True,
        description = (
            "Whether downloaded images are cached on disk. False "
            "downloads every time and writes nothing."
        ),
    )
    # A plain `None` default rather than a `default_factory`: the
    # per-user folder is resolved by `resolve_directory` when the cache
    # is opened, so a configuration written to JSON carries `null`
    # rather than this machine's own folder.
    directory:       Path | None           = Field(
        default     = None,
        description = (
            "Folder downloaded images are cached in. Null uses images "
            "in the per-user cache directory."
        ),
    )
    ttl:             TTL | None            = Field(
        default     = None,
        description = (
            "How long a cached image is trusted before it is fetched "
            "again. Null or 0 is forever."
        ),
    )
    max_cache_bytes: NonNegativeInt | None = Field(
        default     = None,
        description = "Cap in bytes on the image folder. Null is no cap.",
    )
    timeout:         Seconds               = Field(
        default     = 30.0,
        description = "Seconds to wait for one image download.",
    )

    def resolve_directory(self) -> Path:
        """
        Return the folder downloaded images are cached in.

        Returns
        -------
        `Path`
            `directory` as given, or ``images`` in the per-user cache
            directory when it is `None`. Not created here; the client
            makes it on the first write.

        Notes
        -----
        Says nothing about whether the cache is on: `enabled` is that,
        and a caller checks it first.
        """
        if self.directory is not None:
            return self.directory
        return default_image_dir()

    @model_validator(mode="after")
    def _folder_needs_a_cache(self) -> Self:
        # The rule `StorageConfig` follows: naming a folder and then
        # asking for no folder is two answers to one question, and
        # guessing which was meant is how a run silently caches nothing.
        if not self.enabled and self.directory is not None:
            raise ValueError(
                "images.enabled is false but images.directory names "
                f"{self.directory}: drop the folder to use no image "
                f"cache, or set enabled to true to use that folder",
            )
        return self
