"""Holds the response-cache contract and the two built-in stores.

A cache here maps a request key to response bytes with a time to live,
and that is its whole scope. A response cache is keyed by method, URL,
parameters and headers, credentials included, and answers only an exact
repeat. A data store holds
normalised rows an SDK queries, filters and sorts. Endpoint owns the
first and never the second.

A client given one uses it to revalidate: a GET response carrying an
``ETag`` is stored, and the next identical GET sends that ``ETag``. The
stored body is used only when the API answers 304, so nothing stale is
ever returned.

Not implemented, and not planned here: ``Cache-Control`` semantics,
``Vary`` handling and negative caching. An SDK needing RFC 9111 should
reach for ``hishel`` instead.
"""
from .keys import request_key
from .cache import Cache
from .async_cache import AsyncCache
from .memory import MemoryCache
from .sqlite import SQLiteCache


__all__ = (
    "MemoryCache",
    "SQLiteCache",
    "request_key",
    "AsyncCache",
    "Cache",
)
