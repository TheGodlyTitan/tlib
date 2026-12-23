from __future__ import annotations
from typing import runtime_checkable, Protocol


__all__ = (
    "DEFAULT_TTL",
    "Cache",
)


DEFAULT_TTL = 300
"""Seconds an entry lives when neither the caller nor the store says."""


@runtime_checkable
class Cache(Protocol):
    """Stores response bytes against a key, blocking on each call.

    Structural, so a Django, Redis or diskcache adapter satisfies it
    without importing anything from this package.

    An exception from `get` or `set` does not fail a call: it is logged as
    a warning, and the call goes on as if nothing were stored.
    """

    def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        ...

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key` for `ttl` seconds."""
        ...

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        ...

    def clear(self) -> None:
        """Remove every entry."""
        ...
