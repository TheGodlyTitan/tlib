from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "ImageType",
)


class ImageType(ScrydexEnum):
    """Which face of a card an image shows."""

    FRONT = "front"
    BACK  = "back"
