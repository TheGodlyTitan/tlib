from __future__ import annotations
import time

from .cache import DEFAULT_TTL


__all__ = (
    "MemoryCache",
)


class MemoryCache:
    """Holds entries in a dictionary for the life of the process.

    Notes
    -----
    Unbounded: nothing evicts an entry before its time to live expires,
    so a long-lived client caching many distinct requests grows without
    limit.
    """

    def __init__(self, default_ttl: int = DEFAULT_TTL) -> None:
        self.default_ttl = default_ttl
        self.store: dict[str, tuple[bytes, float | None]] = {}

    def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        entry = self.store.get(key)
        if entry is None:
            return None

        value, expires_at = entry
        if expires_at is not None and time.monotonic() > expires_at:
            self.store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key`.

        Parameters
        ----------
        ttl
            Seconds to keep the entry. `None` uses `default_ttl`; zero
            keeps it until the process ends.
        """
        seconds    = self.default_ttl if ttl is None else ttl
        expires_at = time.monotonic() + seconds if seconds else None
        self.store[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        self.store.pop(key, None)

    def clear(self) -> None:
        """Remove every entry."""
        self.store.clear()

    def __len__(self) -> int:
        return len(self.store)
