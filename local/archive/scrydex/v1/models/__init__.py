"""Shared models: the shapes that are the same in every domain.

docs/reference/models.md "No shared card parent" is why this directory is
small — a domain model states its own fields, and only structural shapes
with no domain content are defined once here.
"""

from .base import ScrydexModel
from .image import Image, ImageType
from .paginated_response import PaginatedResponse

__all__ = ("ScrydexModel", "Image", "ImageType", "PaginatedResponse")
