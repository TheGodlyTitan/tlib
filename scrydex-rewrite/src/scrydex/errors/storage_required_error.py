from __future__ import annotations

from .storage_error import StorageError


__all__ = (
    "StorageRequiredError",
)


class StorageRequiredError(StorageError):
    """An operation requiring persistent storage when it is disabled.

    An in-memory database supports lookups but cannot retain a sync.

    Attributes
    ----------
    asked : `str`
        Name of the operation requiring persistence.
    """

    def __init__(self, asked: str) -> None:
        self.asked = asked

        super().__init__(
            f"{asked} needs a database to write to; set "
            f"storage.enabled in the configuration, or use the matching "
            f"get_ call",
        )
