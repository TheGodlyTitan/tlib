import sqlite3
import time

class SQLiteCache(BaseCache):
    """Persistent, zero-dependency disk/database cache using stdlib sqlite3."""

    def __init__(self, db_path: str = ".api_cache.db", default_ttl: int = 300) -> None:
        self.default_ttl = default_ttl
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS api_cache (
                key TEXT PRIMARY KEY,
                value BLOB NOT NULL,
                expires_at REAL
            )
            """
        )
        self._conn.commit()

    def get(self, key: str) -> bytes | None:
        row = self._conn.execute(
            "SELECT value, expires_at FROM api_cache WHERE key = ?", (key,)
        ).fetchone()
        if not row:
            return None

        value, expires_at = row
        if expires_at is not None and time.time() > expires_at:
            self.delete(key)
            return None
        return value

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        effective_ttl = ttl if ttl is not None else self.default_ttl
        expires_at = (time.time() + effective_ttl) if effective_ttl else None
        self._conn.execute(
            "INSERT OR REPLACE INTO api_cache (key, value, expires_at) VALUES (?, ?, ?)",
            (key, value, expires_at),
        )
        self._conn.commit()

    def delete(self, key: str) -> None:
        self._conn.execute("DELETE FROM api_cache WHERE key = ?", (key,))
        self._conn.commit()

    def clear(self) -> None:
        self._conn.execute("DELETE FROM api_cache")
        self._conn.commit()
