"""Holds the Minecraft API's own exceptions.

Each extends the framework exception for its status, so a caller who has
never heard of this API can still write ``except NotFoundError``. That
inheritance is the whole pattern an SDK follows.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import ConflictError, NotFoundError

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "InventorySlotOccupiedError",
    "ServerConflictError",
    "ServerNotFoundError",
    "WorldNotFoundError",
    "MinecraftError",
)


class MinecraftError:
    """Mixin reading the API's structured error envelope.

    Every error this API returns carries ``error.code``,
    ``error.message`` and ``error.request_id``. The framework imposes no
    error schema, so reading one is the SDK's job.
    """

    @property
    def envelope(self) -> dict[str, Any]:
        """Return the ``error`` object, or an empty mapping if absent."""
        body = getattr(self, "body", None)
        if not isinstance(body, dict):
            return {}
        error = body.get("error")
        return error if isinstance(error, dict) else {}

    @property
    def code(self) -> str | None:
        """Return the API's own error code, such as ``SERVER_NOT_FOUND``."""
        return self.envelope.get("code")

    @property
    def request_id(self) -> str | None:
        """Return the request identifier to quote when reporting a fault."""
        return self.envelope.get("request_id")


class ServerNotFoundError(MinecraftError, NotFoundError):
    """No server exists with the requested identifier."""


class WorldNotFoundError(MinecraftError, NotFoundError):
    """No world exists with the requested identifier on that server."""


class ServerConflictError(MinecraftError, ConflictError):
    """The server is already in the state the action would produce."""


class InventorySlotOccupiedError(MinecraftError, ConflictError):
    """The target inventory slot already holds an item."""
