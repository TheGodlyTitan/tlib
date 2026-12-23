from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.errors import StorageError

if TYPE_CHECKING:
    from .migration import Migration


__all__ = (
    "StorageMigrationError",
)


class StorageMigrationError(StorageError):
    """The database could not be brought up to this release's schema.

    Raised on open, before anything is read. Retrying will not help: the
    remedy is upgrading scrydex, `StorageManager.reindex`, or pointing
    ``storage.db_path`` at a different file, as the message says.

    Attributes
    ----------
    at : `int`
        The generation the file was stamped at when the upgrade stopped.
        Steps before `step` stay committed.
    target : `int`
        The generation this release migrates to.
    step : `Migration` | `None`
        The step that refused or failed, or `None` if the file was
        refused before any step ran (written by a newer release).
    """

    def __init__(
        self,
        message: str,
        *,
        at: int,
        target: int,
        step: Migration | None = None,
    ) -> None:
        super().__init__(message)
        self.at = at
        self.target = target
        self.step = step