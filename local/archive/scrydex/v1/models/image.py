"""An image block. Structural, with no domain content, so it lives here."""

from __future__ import annotations

from enum import StrEnum

from pydantic import HttpUrl

from .base import ScrydexModel

__all__ = ("Image", "ImageType")


class ImageType(StrEnum):
    FRONT = "front"
    BACK = "back"


# Declared after ImageType, so Pydantic resolves the annotation when the
# class is created rather than on a later rebuild.
class Image(ScrydexModel):
    type: ImageType
    small: HttpUrl
    medium: HttpUrl
    large: HttpUrl
