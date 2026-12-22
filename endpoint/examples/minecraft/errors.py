"""Holds the Minecraft API's own exceptions.

`MinecraftError` is the client's `ERROR_BASE`, so every failure is one and
is also the framework exception for its status. A caller may catch
everything this API reports with one, or write ``except NotFoundError``
without knowing the API. A class is written only where it says more.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import (
    HTTPStatusError,
    ConflictError,
    NotFoundError,
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "read_message",
    "InventorySlotOccupiedError",
    "ServerConflictError",
    "ServerNotFoundError",
    "WorldNotFoundError",
    "MinecraftError",
)


def read_message(body: Any) -> str | None:
    """Return the message in the API's error envelope."""
    message: str = body["error"]["message"]
    return message


class MinecraftError(HTTPStatusError):
    """Any failure the API documents, with its structured envelope read.

    Every error this API returns carries ``error.code``,
    ``error.message`` and ``error.request_id``. The framework imposes no
    error schema, so reading one is the SDK's job.
    """

    @property
    def envelope(self) -> dict[str, Any]:
        """Return the ``error`` object, or an empty mapping if absent."""
        body  = self.body
        error = body.get("error") if isinstance(body, dict) else None
        return error if isinstance(error, dict) else {}

    @property
    def code(self) -> str | None:
        """Return the API's own error code, such as ``SERVER_NOT_FOUND``."""
        return self.envelope.get("code")

    @property
    def request_id(self) -> str | None:
        """Return the request identifier to quote when reporting a fault."""
        return self.envelope.get("request_id")


# ── Where The Operation Says More ────────────────────────────────────────────

class ServerNotFoundError(MinecraftError, NotFoundError):
    """No server exists with the requested identifier."""


class WorldNotFoundError(MinecraftError, NotFoundError):
    """No world exists with the requested identifier on that server."""


class ServerConflictError(MinecraftError, ConflictError):
    """The server is already in the state the action would produce."""


class InventorySlotOccupiedError(MinecraftError, ConflictError):
    """The target inventory slot already holds an item."""
