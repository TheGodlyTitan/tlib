from __future__ import annotations

from .scrydex_exception import ScrydexException


__all__ = (
    "LibraryError",
)


class LibraryError(ScrydexException):
    """Base class for local refusals before the requested operation runs."""
