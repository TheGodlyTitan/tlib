# Module: cache.cache

- Stage: verified
- File: endpoint/src/endpoint/cache/cache.py

## cache.cache-01: The protocol does not say what `ttl=None` means, the only value the client passes

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/cache/cache.py:30`, `endpoint/src/endpoint/cache/cache.py:12`. `Cache.set`, line 30; `DEFAULT_TTL` docstring, line 12; also `AsyncCache.set`
- Files: `endpoint/src/endpoint/cache/cache.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`set` says "Store `value` under `key` for `ttl` seconds". The engine always calls `cache.set(key, value)`, so an adapter always gets `None`. An adapter written from this text can fail on every write. The failure is only a warning, so it then never caches. `DEFAULT_TTL` says it applies "when neither the caller nor the store says", but the client never gives it to a store of your own.

### Evidence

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

### Cause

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

### Context

- **Callers:** `Cache` is used at `endpoint/src/endpoint/clients/base.py:123`, `endpoint/src/endpoint/clients/base.py:249`, `endpoint/src/endpoint/clients/base.py:250`, `endpoint/src/endpoint/clients/client.py:59`, `endpoint/src/endpoint/clients/client.py:60`, `endpoint/src/endpoint/clients/options.py:45`, `endpoint/src/endpoint/engine/runtime.py:122`; `DEFAULT_TTL` is used at `endpoint/src/endpoint/cache/memory.py:22`, `endpoint/src/endpoint/cache/sqlite.py:41`. Found by searching for the name.

### Fix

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

### Test

None needed for text.

### Verified

confirmed -- a store written from the protocol's text fails on every write with only a warning, and never caches

## Considered

- A Redis or Django adapter is said to satisfy it "without importing anything". That is true: the protocol is structural and asks for four methods.
- "An exception from `get` or `set` does not fail a call" is true: both calls in `engine/exchange.py` sit inside `except Exception`, and `tests/test_reliability.py` checks both.
- `set` does not say that zero means no limit. That is the choice of the two built-in stores, and each says so.

Every mutation tried is in `../original/modules/cache.cache.md`.

## Minor

- none

## Unproven

- none
