# --- Written by the EU in their Django project ---
from django.core.cache import cache as django_cache
from my_api_wrapper import MyClient

class DjangoCacheAdapter:
    """Satisfies my_project_base.Cache via structural typing."""

    def get(self, key: str) -> bytes | None:
        return django_cache.get(key)

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        django_cache.set(key, value, timeout=ttl)

    def delete(self, key: str) -> None:
        django_cache.delete(key)

    def clear(self) -> None:
        django_cache.clear()

# Works immediately with Postgres, Redis, or Memcached configured in Django's settings.py!
client = MyClient(api_key="...", cache=DjangoCacheAdapter())
