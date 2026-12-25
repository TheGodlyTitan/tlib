from __future__ import annotations

from .library_error import LibraryError


__all__ = (
    "UnsupportedResourceError",
)


class UnsupportedResourceError(LibraryError):
    """An endpoint family unavailable for the requested game.

    Attributes
    ----------
    tcg : `str`
        Game's API path segment.
    resource : `str`
        Requested endpoint family, such as ``products``.
    """

    def __init__(self, tcg: str, resource: str) -> None:
        self.tcg      = tcg
        self.resource = resource
        super().__init__(f"{tcg} does not serve {resource}")
