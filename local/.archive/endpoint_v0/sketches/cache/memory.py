import hashlib
import time
from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable

# 1. Structural Protocol (So EUs can plug in Redis, DiskCache, etc.)
@runtime_checkable
class Cache(Protocol):
    def get(self, key: str) -> bytes | None: ...
    def set(self, key: str, value: bytes, ttl: int | None = None) -> None: ...
    def delete(self, key: str) -> None: ...
    def clear(self) -> None: ...

# 2. Abstract Base Class (Shared cache-key hashing & TTL helpers)
class BaseCache(ABC):
    @staticmethod
    def make_key(method: str, url: str, params: dict | None = None) -> str:
        raw = f"{method.upper()}:{url}:{sorted(params.items()) if params else ''}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @abstractmethod
    def get(self, key: str) -> bytes | None: ...

    @abstractmethod
    def set(self, key: str, value: bytes, ttl: int | None = None) -> None: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def clear(self) -> None: ...

# 3. Built-in Zero-Dependency In-Memory TTL Cache
class MemoryCache(BaseCache):
    def __init__(self, default_ttl: int = 60) -> None:
        self.default_ttl = default_ttl
        self._store: dict[str, tuple[bytes, float | None]] = {}

    def get(self, key: str) -> bytes | None:
        entry = self._store.get(key)
        if not entry:
            return None
        value, expires_at = entry
        if expires_at is not None and time.monotonic() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        effective_ttl = ttl if ttl is not None else self.default_ttl
        expires_at = (time.monotonic() + effective_ttl) if effective_ttl else None
        self._store[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()
