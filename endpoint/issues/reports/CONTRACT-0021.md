---
id: CONTRACT-0021
title: "The protocol does not say what `ttl=None` means, the only value the client passes"
type: contract
severity: low
status: fixed
where: "src/endpoint/cache/cache.py:30"
symbol: "Cache.set"
files:
  - "src/endpoint/cache/cache.py"
depends: []
after: []
known_as:
  - "HUNT-001/cache.cache-01"
question: ""
answer: ""
note: ""
commits:
  - "a4ec33e1540b0942f7c359533d8ffd1d02ff5e8a"
duplicate_of: ""
---

## Problem

`set` says "Store `value` under `key` for `ttl` seconds". The engine always calls `cache.set(key, value)`, so an adapter always gets `None`. An adapter written from this text can fail on every write. The failure is only a warning, so it then never caches. `DEFAULT_TTL` says it applies "when neither the caller nor the store says", but the client never gives it to a store of your own.

## Evidence

```python
class Store:                      # written from the Cache protocol alone
    def __init__(self): self.data = {}
    def get(self, key):
        value, until = self.data.get(key, (None, 0))
        return value if time.time() < until else None
    def set(self, key, value, ttl=None):
        print("set called with ttl =", ttl)
        self.data[key] = (value, time.time() + ttl)   # "for ttl seconds"
    def delete(self, key): self.data.pop(key, None)
    def clear(self): self.data.clear()

wire = MockTransport([Route("GET", "/x", content=b"{}", headers={"ETag": "v"})])
api  = Client("https://a.test", transport=wire, cache=Store())
api.request("GET", "/x", dict); api.request("GET", "/x", dict)
print("If-None-Match on 2nd call:", "if-none-match" in wire.last.headers)
```
```
set called with ttl = None
the cache could not be written: TypeError
set called with ttl = None
the cache could not be written: TypeError
If-None-Match on 2nd call: False
```
`engine/exchange.py` line 90: `yield partial(cache.set, key, write_entry(head))`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/cache/cache.py:11-13`:

```python
DEFAULT_TTL = 300
"""Seconds an entry lives when neither the caller nor the store says."""

```

`endpoint/src/endpoint/cache/cache.py:29-31`:

```python

    def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key` for `ttl` seconds."""
```

## Context

- **Callers:** `Cache` is used at `endpoint/src/endpoint/clients/base.py:123`, `endpoint/src/endpoint/clients/base.py:249`, `endpoint/src/endpoint/clients/base.py:250`, `endpoint/src/endpoint/clients/client.py:59`, `endpoint/src/endpoint/clients/client.py:60`, `endpoint/src/endpoint/clients/options.py:45`, `endpoint/src/endpoint/engine/runtime.py:122`; `DEFAULT_TTL` is used at `endpoint/src/endpoint/cache/memory.py:22`, `endpoint/src/endpoint/cache/sqlite.py:41`. Found by searching for the name.

Legacy HUNT-001/cache.cache-01 · local/endpoint/hunts/001/findings.md:191 · local/endpoint/hunts/001/modules/cache.cache.md:6

`endpoint/src/endpoint/cache/cache.py:30`, `endpoint/src/endpoint/cache/cache.py:12`. `Cache.set`, line 30; `DEFAULT_TTL` docstring, line 12; also `AsyncCache.set`

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/cache.cache.md:5, trace.md:92. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits a4ec33e.

## Fix

Text only.
```python
"""Seconds a built-in store keeps an entry when nothing else is said."""
```
```python
def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
    """Store `value` under `key` for `ttl` seconds.

    A client passes no `ttl`, so `None` must work: the store then
    chooses how long to keep the entry.
    """
```

**Trade-offs and behavior changes:**

None. Docstrings only; `tests` (1603 passed, 1 skipped), ruff and mypy pass with it. It promises nothing new: both built-in stores already do this.

## Test

None needed for text.

## Verified

confirmed -- a store written from the protocol's text fails on every write with only a warning, and never caches
