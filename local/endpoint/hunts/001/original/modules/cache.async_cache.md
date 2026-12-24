# cache.async_cache
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## cache.async_cache-01: Nothing checks that the methods of AsyncCache are awaited
- Verdict:   confirmed -- each of the four mutations passes `tests` and mypy today; with the assignment mypy reports 1 error for each
- Final severity: low
- Where:     `AsyncCache.get`, `set`, `delete`, `clear`, lines 14 to 28
- Type:      test
- Severity:  low
- Problem:   `AsyncCache` is public, and its whole difference from `Cache` is that its methods are `async`. If any of them loses `async`, the suite and mypy still pass. A type-checked SDK with a real async store would then be refused wherever it names `AsyncCache`.
- Evidence:  In a copy, `sed -i "s/async def get(/def get(/" src/endpoint/cache/async_cache.py`, then the same for `set`, `delete` and `clear`, one at a time. Each time: `mypy` says `Success: no issues found in 232 source files`, and `pytest tests` passes (`1603 passed, 1 skipped`). `tests/public_interface.txt` records the signatures without `async`. The same mutation of `Cache.get` is caught by mypy, so `Cache` needs nothing.
- Fix:       In `tests/typing/accepted.py`, import `AsyncCache` beside `MemoryCache` and add:
  ```python
  class RemoteStore:
      async def get(self, key: str) -> bytes | None: ...
      async def set(self, key: str, value: bytes, ttl: int | None = None) -> None: ...
      async def delete(self, key: str) -> None: ...
      async def clear(self) -> None: ...


  remote: AsyncCache = RemoteStore()
  ```
- Trade-off: None. Test file only. With it, the unmutated copy passes mypy and ruff.
- Test:      The assignment itself. With `def get` or `def delete` in the protocol, mypy reports `Found 1 error` at that line.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 10 | Remove `@runtime_checkable` | full, mypy | survived | The library never calls `isinstance` on it, and no page promises that a caller can |
| 2 | 14 | `async def get` to `def get` | full, mypy | survived | cache.async_cache-01 |
| 3 | 18 | `async def set` to `def set` | full, mypy | survived | cache.async_cache-01 |
| 4 | 22 | `async def delete` to `def delete` | full, mypy | survived | cache.async_cache-01 |
| 5 | 26 | `async def clear` to `def clear` | full, mypy | survived | cache.async_cache-01 |
| 6 | 26 | Remove the `clear` method | related | caught | `test_public_interface.py` |

## Considered and kept
- `isinstance(MemoryCache(), AsyncCache)` is `True`, because a runtime protocol checks names only. Nothing in `src`, `examples` or `docs` uses `isinstance` on either protocol. `Client.check_cache` rightly asks `iscoroutinefunction(cache.get)`.
- `delete` and `clear` are required though the engine never calls them. They are how an application empties its own store, and `docs/guides/extending.md` lists all four.
- `set` does not say what `ttl=None` means: the same gap as in `Cache`, fixed by cache.cache-01.

## Unproven
None.
