from __future__ import annotations

from .storage_error import StorageError


__all__ = (
    "StorageMigrationError",
)


class StorageMigrationError(StorageError):
    """A database file this release cannot use. The file is unchanged.

    Attributes
    ----------
    at : `int`
        Schema generation the file is at.
    target : `int`
        Schema generation required by this release.
    step : `None`
        The upgrade step that failed. This release has none.
    """

    def __init__(
        self, message: str, *,
        at:     int,
        target: int,
    ) -> None:
        self.at     = at
        self.target = target
        self.step   = None

        super().__init__(message)
