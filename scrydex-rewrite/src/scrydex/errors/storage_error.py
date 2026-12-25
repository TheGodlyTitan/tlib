from __future__ import annotations

from .scrydex_exception import ScrydexException


__all__ = (
    "StorageError",
)


class StorageError(ScrydexException):
    """Base class for local storage failures."""
