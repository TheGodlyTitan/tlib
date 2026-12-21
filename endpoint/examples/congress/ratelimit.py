"""States the hourly allowance api.data.gov reports on every response.

The gateway sends ``X-RateLimit-Limit`` and ``X-RateLimit-Remaining`` and
no ``Retry-After``, so watching `remaining` fall is the only way to see a
429 coming. Endpoint's own `RateLimitTracker` reads both headers:

```python
tracker = RateLimitTracker()
client  = AsyncCongress(api_key=key, on_response=tracker)
```
"""
from __future__ import annotations

from endpoint import RateLimitTracker, RateLimit


__all__ = (
    "HOURLY_ALLOWANCE",
    "RateLimitTracker",
    "RateLimit",
)


HOURLY_ALLOWANCE = 5000
"""Requests api.data.gov allows per hour, as its documentation states."""
