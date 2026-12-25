from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "ImageSize",
)


class ImageSize(ScrydexEnum):
    """Which rendered size of an image to read."""

    SMALL  = "small"
    MEDIUM = "medium"
    LARGE  = "large"
