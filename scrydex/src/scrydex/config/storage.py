"""The storage section: the database, and how long its rows last."""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

from pydantic import (
    model_validator,
    field_validator,
    NonNegativeInt,
    Field,
)

from .utils import default_cache_db
from .model import ConfigModel
from .types import TTL

if TYPE_CHECKING:
    from typing import Self


__all__ = (
    "StorageConfig",
)


class StorageConfig(ConfigModel):
    """
    The local database that stores API data.

    Attributes
    ----------
    enabled : `bool`
        Whether anything is written to disk. The only switch for
        storage: `False` opens an in-memory database instead, so every
        retrieval reaches the API unless this same client already bought
        it, and a call whose whole purpose is the database raises
        `StorageRequiredError`. Defaults to `True`.
    db_path : `Path` | `None`
        Where the database goes, and nothing else. `None`, the default,
        gives ``scrydex.db`` in the per-user cache directory for the
        operating system; a path gives that file, whose parent
        directory must already exist. Turning storage off is `enabled`,
        not a `None` here.
    endpoint_ttl : `TTL` | `None`
        How long a stored endpoint response stays valid before it is
        requested again. `None`, the default, means forever, so a stored
        response never costs a second credit. `0` means the same.
    entity_ttl : `TTL` | `None`
        How long a stored card, expansion, listing or product stays
        valid before a retrieval passes over it and pays to fetch it
        again. `None`, the default, and `0` both mean forever, which is
        what keeps a filled database free.
    max_response_bytes : `NonNegativeInt` | `None`
        A cap in bytes on the stored response bodies. `None`, the
        default, is no cap, and the file grows as far as what is swept
        into it. Set it and the first connection a client opens prunes
        the oldest replayable bodies until the rest fit, so the file can
        stay over the cap and nothing paid for is lost. `StorageManager`
        is the whole management surface, reached as ``client.storage``.
    """

    enabled:            bool                  = Field(
        default     = True,
        description = (
            "Whether API data is written to disk. False opens an "
            "in-memory database instead, kept for the life of the "
            "client."
        ),
    )
    # A plain `None` default rather than a `default_factory`: the
    # per-user path is resolved by `resolve_db_path` when the database
    # is opened, so a configuration written to JSON carries `null`
    # rather than this machine's own folder.
    db_path:            Path | None           = Field(
        default     = None,
        description = (
            "Path to the database file. Null uses scrydex.db in the "
            "per-user cache directory."
        ),
    )
    endpoint_ttl:       TTL | None            = Field(
        default     = None,
        description = (
            "How long a stored response stays valid. Null or 0 is "
            "forever."
        ),
    )
    entity_ttl:         TTL | None            = Field(
        default     = None,
        description = (
            "How long a stored card, expansion, listing or product "
            "stays valid. Null or 0 is forever."
        ),
    )
    # A cap below zero is not a smaller cap, it is a prune of everything
    # prunable with nothing in the config saying so.
    max_response_bytes: NonNegativeInt | None = Field(
        default     = None,
        description = (
            "Cap in bytes on the stored response bodies. Null is no cap."
        ),
    )

    def resolve_db_path(self) -> Path:
        """
        Return the file the database is opened on, creating its folder.

        Returns
        -------
        `Path`
            `db_path` as given, or ``scrydex.db`` in the per-user cache
            directory when it is `None`, whose parent is made if it is
            not there. The file itself is not created, so a local client
            still sees a missing database as missing.

        Notes
        -----
        Says nothing about whether storage is on: `enabled` is that, and
        a caller checks it first.
        """
        if self.db_path is not None:
            return self.db_path
        return default_cache_db()

    @field_validator("db_path", mode="after")
    @classmethod
    def _validate_db_path(cls, value: Path | None) -> Path | None:
        # `None` is the default folder, resolved on open rather than
        # here, so there is no path to check.
        if value is None:
            return None
        value = value.expanduser()
        if not value.parent.is_dir():
            raise ValueError(
                f"db_path parent directory does not exist: {value.parent}",
            )
        return value

    @model_validator(mode="after")
    def _path_needs_storage(self) -> Self:
        # Naming a file and then asking for no file is two answers to
        # one question, and guessing which was meant is how a run
        # silently stores nothing.
        if not self.enabled and self.db_path is not None:
            raise ValueError(
                "storage.enabled is false but storage.db_path names "
                f"{self.db_path}: drop the path to store nothing on "
                f"disk, or set enabled to true to use that file",
            )
        return self
