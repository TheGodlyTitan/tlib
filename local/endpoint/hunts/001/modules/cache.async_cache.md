# Module: cache.async_cache

- Stage: verified
- File: endpoint/src/endpoint/cache/async_cache.py

## cache.async_cache-01: Nothing checks that the methods of AsyncCache are awaited

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/cache/async_cache.py:14-28`. `AsyncCache.get`, `set`, `delete`, `clear`, lines 14 to 28
- Files: `endpoint/tests/typing/accepted.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`AsyncCache` is public, and its whole difference from `Cache` is that its methods are `async`. If any of them loses `async`, the suite and mypy still pass. A type-checked SDK with a real async store would then be refused wherever it names `AsyncCache`.

### Evidence

In a copy, `sed -i "s/async def get(/def get(/" src/endpoint/cache/async_cache.py`, then the same for `set`, `delete` and `clear`, one at a time. Each time: `mypy` says `Success: no issues found in 232 source files`, and `pytest tests` passes (`1603 passed, 1 skipped`). `tests/public_interface.txt` records the signatures without `async`. The same mutation of `Cache.get` is caught by mypy, so `Cache` needs nothing.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 14 | `async def get` to `def get` | full, mypy | survived | cache.async_cache-01 |
| 3 | 18 | `async def set` to `def set` | full, mypy | survived | cache.async_cache-01 |
| 4 | 22 | `async def delete` to `def delete` | full, mypy | survived | cache.async_cache-01 |
| 5 | 26 | `async def clear` to `def clear` | full, mypy | survived | cache.async_cache-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/cache/async_cache.py:13-28`:

```python

    async def get(self, key: str) -> bytes | None:
        """Return the stored bytes, or `None` if absent or expired."""
        ...

    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Store `value` under `key` for `ttl` seconds."""
        ...

    async def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        ...

    async def clear(self) -> None:
        """Remove every entry."""
        ...
```

### Context

- **Callers:** `AsyncCache` is used at `endpoint/src/endpoint/clients/base.py:123`, `endpoint/src/endpoint/clients/base.py:249`, `endpoint/src/endpoint/clients/base.py:250`, `endpoint/src/endpoint/clients/client.py:59`, `endpoint/src/endpoint/clients/client.py:60`, `endpoint/src/endpoint/clients/options.py:45`, `endpoint/src/endpoint/engine/runtime.py:122`. Found by searching for the name.

### Fix

In `tests/typing/accepted.py`, import `AsyncCache` beside `MemoryCache` and add:
```python
class RemoteStore:
    async def get(self, key: str) -> bytes | None: ...
    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None: ...
    async def delete(self, key: str) -> None: ...
    async def clear(self) -> None: ...


remote: AsyncCache = RemoteStore()
```

**Trade-offs and behavior changes:**

None. Test file only. With it, the unmutated copy passes mypy and ruff.

### Test

The assignment itself. With `def get` or `def delete` in the protocol, mypy reports `Found 1 error` at that line.

### Verified

confirmed -- each of the four mutations passes `tests` and mypy today; with the assignment mypy reports 1 error for each

## Considered

- `isinstance(MemoryCache(), AsyncCache)` is `True`, because a runtime protocol checks names only. Nothing in `src`, `examples` or `docs` uses `isinstance` on either protocol. `Client.check_cache` rightly asks `iscoroutinefunction(cache.get)`.
- `delete` and `clear` are required though the engine never calls them. They are how an application empties its own store, and `docs/guides/extending.md` lists all four.
- `set` does not say what `ttl=None` means: the same gap as in `Cache`, fixed by cache.cache-01.

Every mutation tried is in `../original/modules/cache.async_cache.md`.

## Minor

- none

## Unproven

- none
