from __future__ import annotations
from typing import (
    runtime_checkable, 
    Protocol,
)


__all__ = (
    "DEFAULT_TTL",
    "Cache",
)


DEFAULT_TTL = 300
"""Seconds a built-in store keeps an entry when nothing else is said."""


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
        """Store `value` under `key` for `ttl` seconds.

        A client passes no `ttl`, so `None` must work: the store then
        chooses how long to keep the entry.
        """
        ...

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        ...

    def clear(self) -> None:
        """Remove every entry."""
        ...
