"""What an image URL must look like, since it names a file on this machine."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from scrydex.errors import ImageError

if TYPE_CHECKING:
    from urllib.parse import SplitResult


__all__ = (
    "IMAGE_HOST",
    "IMAGE_SCHEME",
    "URL_SEGMENTS",
    "check_origin",
    "check_url",
)


IMAGE_HOST = "images.scrydex.com"
"""The one host images are fetched from."""

IMAGE_SCHEME = "https"
"""The one scheme images are fetched over."""

URL_SEGMENTS = 3
"""Every image URL path is ``{tcg}/{id}/{variant}``."""


def check_origin(url: str) -> SplitResult:
    """Return the parts of a URL on the image host.

    Raises
    ------
    `ImageError`
        If the scheme, host or port is another, or the URL holds a login.
    """
    try:
        parts = urlsplit(url)
        port  = parts.port
    except ValueError:
        raise ImageError(f"not a URL: {url}", url=url) from None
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
    if port not in (None, 443):
        raise ImageError(
            f"not a Scrydex image URL: expected port 443, got {port}", url=url,
        )
    # HTTPX would send it to the host as an ``Authorization`` header.
    if "@" in parts.netloc:
        raise ImageError(
            "not a Scrydex image URL: it holds a user name or password",
            url=url,
        )
    return parts


def check_url(url: str) -> list[str]:
    """Return the path segments of a Scrydex image URL.

    Raises
    ------
    `ImageError`
        If `check_origin` refuses it, or the path is not three segments that
        each name a plain file.
    """
    parts    = check_origin(url)
    segments = [segment for segment in parts.path.split("/") if segment]
    if len(segments) != URL_SEGMENTS or not all(map(is_plain_name, segments)):
        raise ImageError(
            f"image URL path is not {{tcg}}/{{id}}/{{variant}}: {url}",
            url=url,
        )

    return segments


def is_plain_name(segment: str) -> bool:
    """Return whether a segment names one file, the same on every system.

    Windows reads a backslash as a separator and a colon as a drive or a
    stream, and drops a trailing dot or space. ``.part`` marks a write in
    progress.
    """
    return not (
        segment.endswith((".", " ", ".part"))
        or "\\" in segment
        or ":" in segment
        or not segment.isprintable()
    )
