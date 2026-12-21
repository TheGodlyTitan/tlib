from __future__ import annotations
from typing import runtime_checkable, Protocol


__all__ = (
    "AsyncCache",
)


@runtime_checkable
class AsyncCache(Protocol):
    """The awaited twin of `Cache`, for a store reached over a socket."""

    async def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        ...

    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key` for `ttl` seconds."""
        ...

    async def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        ...

    async def clear(self) -> None:
        """Remove every entry."""
        ...
