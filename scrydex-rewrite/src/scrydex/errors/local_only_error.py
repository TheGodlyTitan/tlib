from __future__ import annotations

from .library_error import LibraryError


__all__ = (
    "LocalOnlyError",
)


class LocalOnlyError(LibraryError):
    """An operation that requires API access on a local client.

    A missing record in a lookup by ID raises `NotFoundError` instead.

    Attributes
    ----------
    asked : `str`
        API path or name of the requested operation.
    """

    def __init__(self, asked: str) -> None:
        self.asked = asked

        super().__init__(f"a local client cannot reach the API: {asked}")
