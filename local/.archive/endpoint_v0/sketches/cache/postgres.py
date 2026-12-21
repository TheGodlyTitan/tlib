# --- Written by the EU in their Postgres app ---
import time

class PostgresCacheAdapter:
    def __init__(self, conn) -> None:
        self.conn = conn

    def get(self, key: str) -> bytes | None:
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT payload, expires_at FROM api_cache WHERE cache_key = %s",
                (key,),
            )
            row = cur.fetchone()
            if not row:
                return None
            payload, expires_at = row
            if expires_at and time.time() > expires_at:
                self.delete(key)
                return None
            return bytes(payload)

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        expires_at = (time.time() + ttl) if ttl else None
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO api_cache (cache_key, payload, expires_at)
                VALUES (%s, %s, %s)
                ON CONFLICT (cache_key)
                DO UPDATE SET payload = EXCLUDED.payload, expires_at = EXCLUDED.expires_at
                """,
                (key, value, expires_at),
            )
        self.conn.commit()

    def delete(self, key: str) -> None:
        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM api_cache WHERE cache_key = %s", (key,))
        self.conn.commit()

    def clear(self) -> None:
        with self.conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE api_cache")
        self.conn.commit()
