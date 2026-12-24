# Module: cache.memory

- Stage: verified
- File: endpoint/src/endpoint/cache/memory.py

## Considered

- Expired entries nothing reads again stay in memory. The class says the store grows without limit, which is true.
- `__len__` makes an empty store false (`bool(MemoryCache())` is `False`). The library tests `cache is None` or `is not None`, and no example or page writes `cache or ...`.
- `get` may remove a value another thread has just set, between its read and its `pop`. The cost is one full request.
- No lock: each step is one dictionary operation, and `test_threads_may_share_one_store` covers it.
- `SQLiteCache` has no `__len__`. `__len__` is not part of the protocol.

Every mutation tried is in `../original/modules/cache.memory.md`.

## Minor

- none

## Unproven

- none
