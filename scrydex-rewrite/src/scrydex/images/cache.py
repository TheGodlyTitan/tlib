"""The image folder: atomic writes, expiry and the byte cap."""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import threading
import asyncio
import secrets
import time
import os

from scrydex.errors import ImageError

from .url import check_url, URL_SEGMENTS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from datetime import timedelta
    from typing import Any


__all__ = (
    "PART_SUFFIX",
    "PART_MAX_AGE",
    "FILE_LOCK",
    "write_atomic",
    "prune_folder",
    "ImageCache",
    "run_file_work",
)


PART_SUFFIX = ".part"
"""Suffix of a write in progress. Never a cache hit, never counted."""

PART_MAX_AGE = 3600.0
"""Seconds before a ``.part`` file counts as abandoned."""

FILE_LOCK = threading.Lock()
"""Held while a cached file is looked at, read, replaced or deleted.

Windows refuses to replace a file another thread has open.
"""


async def run_file_work[ResultT](
    work:  Callable[..., ResultT],
    *args: Any,
) -> ResultT:
    """Run blocking file work in a worker thread, and return its result.

    A thread cannot be stopped, so a cancelled caller is held until the work
    has ended, and is cancelled then.
    """
    task = asyncio.create_task(asyncio.to_thread(work, *args))
    stop: asyncio.CancelledError | None = None
    while not task.done():
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError as exc:
            stop = exc
    try:
        if stop is None:
            return task.result()
        # Asked for, or asyncio reports a failure nobody saw.
        task.exception()
        raise stop
    finally:
        # An error holds this frame, which would hold the error: what the
        # caller has in memory would stay there with them.
        del task, stop


def write_atomic(
    path:    Path,
    data:    bytes,
    allowed: Callable[[Path], bool] | None = None,
) -> None:
    """Write a file so that it is either complete or absent.

    The bytes go to a ``.part`` file beside the target, which then replaces
    it. Missing parent folders are made.

    Parameters
    ----------
    allowed : `Callable[[Path], bool]` | `None`
        Asked about `path` just before it is replaced, once its folders
        exist. `False` leaves it as it was. `None` always replaces it.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{secrets.token_hex(8)}{PART_SUFFIX}")
    try:
        part.write_bytes(data)
        with FILE_LOCK:
            if allowed is None or allowed(path):
                os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def remove_file(path: Path) -> bool:
    """Delete a file, returning `False` if Windows holds it open."""
    try:
        with FILE_LOCK:
            path.unlink(missing_ok=True)
    except PermissionError:
        return False
    return True


def is_link(path: Path) -> bool:
    """Return whether a path is a symlink or a junction."""
    return path.is_symlink() or path.is_junction()


def is_own_name(path: Path) -> bool:
    """Return whether a path is missing, or has exactly the name given.

    Windows also finds a file by its name in other letter case, and by a
    short name such as ``LONGEX~1``.
    """
    # Resolving a link gives the name of what it leads to.
    if is_link(path):
        return path.name in os.listdir(path.parent)
    return path.resolve().name == path.name


def walk_files(directory: Path) -> Iterator[Path]:
    """Yield what is beneath a folder and is no folder, entering no link."""
    for root, folders, names in os.walk(directory):
        folder = Path(root)
        # `os.walk` leaves out a symlink itself.
        folders[:] = [name for name in folders if not (folder / name).is_junction()]
        for name in names:
            yield folder / name


def prune_folder(directory: Path, cap: int) -> int:
    """Delete the oldest downloads until a folder fits under a byte cap.

    Blocking. Abandoned ``.part`` files are deleted whatever the cap, and
    younger ones are left alone and not counted. A file that is open
    elsewhere may be locked, and is skipped. Links to folders and junctions
    are not entered.

    Returns
    -------
    `int`
        How many files were deleted.
    """
    deleted = 0
    now     = time.time()
    files: list[tuple[float, int, Path]] = []
    for path in walk_files(directory):
        with FILE_LOCK:
            if not path.is_file():
                continue
            # A download may finish, renaming its part, while this walks.
            try:
                stat = path.stat()
            except FileNotFoundError:
                continue
        if path.name.endswith(PART_SUFFIX):
            if now - stat.st_mtime >= PART_MAX_AGE:
                deleted += remove_file(path)
            continue
        files.append((stat.st_mtime, stat.st_size, path))

    files.sort(key=lambda entry: entry[0])
    total = sum(size for _, size, _ in files)
    for _, size, path in files:
        if total <= cap:
            break
        if remove_file(path):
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
        path = self.directory.joinpath(*check_url(url))
        # A plain name leaves only through a link. The file itself is left to
        # `read`: looking at one that is being replaced makes that fail.
        linked = any(map(is_link, path.parents[:URL_SEGMENTS - 1]))
        if linked and not self.holds(path.parent):
            raise ImageError(
                f"image URL resolves outside the cache directory: {url}",
                url=url,
            )
        return path

    def holds(self, path: Path) -> bool:
        """Return whether a path is in the folder once links are followed."""
        return path.resolve().is_relative_to(self.directory)

    def is_exact(self, path: Path) -> bool:
        """Return whether no other image's file or folder answers to a path."""
        return all(map(is_own_name, (path, *path.parents[:URL_SEGMENTS - 1])))

    def read(self, path: Path) -> bytes | None:
        """Return a cached image, or `None` to fetch it.

        Blocking. `None` for a file that is missing, expired, empty or
        unreadable, for one cached under another spelling of the name, and
        for a link that leads out of the folder.
        """
        try:
            with FILE_LOCK:
                if not path.is_file() or not self.is_exact(path):
                    return None
                if path.is_symlink() and not self.holds(path):
                    return None
                age = time.time() - path.stat().st_mtime
                if self.ttl > 0 and age >= self.ttl:
                    return None
                return path.read_bytes() or None
        except OSError:
            return None

    def write(self, path: Path, data: bytes) -> None:
        """Cache an image, unless another spelling of its name is cached.

        Blocking.
        """
        write_atomic(path, data, self.is_exact)

    async def prune(self, cap: int) -> int:
        """Run `prune_folder` on this folder, in a worker thread."""
        return await asyncio.to_thread(prune_folder, self.directory, cap)
