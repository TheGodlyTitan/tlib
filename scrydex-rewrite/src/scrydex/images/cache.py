"""The image folder: atomic writes, expiry and the byte cap."""
from __future__ import annotations
from typing import TYPE_CHECKING
import asyncio
import secrets
import time
import os

from scrydex.errors import ImageError

from .url import check_url

if TYPE_CHECKING:
    from datetime import timedelta
    from pathlib import Path


__all__ = (
    "PART_SUFFIX",
    "PART_MAX_AGE",
    "write_atomic",
    "prune_folder",
    "ImageCache",
)


PART_SUFFIX = ".part"
"""Suffix of a write in progress. Never a cache hit, never counted."""

PART_MAX_AGE = 3600.0
"""Seconds before a ``.part`` file counts as abandoned."""


def write_atomic(path: Path, data: bytes) -> None:
    """Write a file so that it is either complete or absent.

    The bytes go to a ``.part`` file beside the target, which then replaces
    it. Missing parent folders are made.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{secrets.token_hex(8)}{PART_SUFFIX}")
    try:
        part.write_bytes(data)
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def prune_folder(directory: Path, cap: int) -> int:
    """Delete the oldest downloads until a folder fits under a byte cap.

    Blocking. Abandoned ``.part`` files are deleted whatever the cap, and
    younger ones are left alone and not counted.

    Returns
    -------
    `int`
        How many files were deleted.
    """
    if not directory.is_dir():
        return 0

    deleted = 0
    now     = time.time()
    files: list[tuple[float, int, Path]] = []
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        # A download may finish, renaming its part, while this walks.
        try:
            stat = path.stat()
        except FileNotFoundError:
            continue
        if path.name.endswith(PART_SUFFIX):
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


class ImageCache:
    """Images on disk, each at its URL's path after the host.

    Parameters
    ----------
    directory : `Path`
        The cache folder, made on the first write.
    ttl : `timedelta` | `None`
        How long a file answers. `None` or zero is forever.
    """

    def __init__(self, directory: Path, ttl: timedelta | None = None) -> None:
        self.directory = directory.expanduser().resolve()
        self.ttl       = 0.0 if ttl is None else ttl.total_seconds()

    def path_for(self, url: str) -> Path:
        """Return where one image URL is cached.

        Raises
        ------
        `ImageError`
            If the URL is refused, or leads out of the cache folder.
        """
        segments = check_url(url)
        path     = self.directory.joinpath(*segments).resolve()
        # Symlinked folders included.
        if not path.is_relative_to(self.directory):
            raise ImageError(
                f"image URL resolves outside the cache directory: {url}",
                url=url,
            )
        return path

    def read(self, path: Path) -> bytes | None:
        """Return a cached image, or `None` if it is missing or expired."""
        try:
            if self.ttl > 0 and time.time() - path.stat().st_mtime >= self.ttl:
                return None
            return path.read_bytes() if path.is_file() else None
        except FileNotFoundError:
            return None

    async def prune(self, cap: int) -> int:
        """Run `prune_folder` on this folder, in a worker thread."""
        return await asyncio.to_thread(prune_folder, self.directory, cap)
