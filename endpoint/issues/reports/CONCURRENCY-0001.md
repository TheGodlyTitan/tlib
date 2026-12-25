---
id: CONCURRENCY-0001
title: "A cache entry stored at the moment its old one expires can be deleted with it"
type: concurrency
severity: low
status: fixed
where: "src/endpoint/cache/sqlite.py:63"
symbol: "SQLiteCache.get"
files:
  - "src/endpoint/cache/sqlite.py"
  - "src/endpoint/cache/memory.py"
  - "tests/test_cache.py"
depends: []
after: []
known_as:
  - "HUNT-002/cache.sqlite-01"
question: "Delete an expired entry only if it is still the one that was read? Today a fresh entry stored in that instant is deleted too, which costs one full request and never gives a wrong answer. The fix breaks nothing but a subclass that expects `get` to call its own `delete`. Recommended: leave it, since no unforced run lost an entry and the harm is one request"
answer: "Fix it: a fresh entry must never be deleted, in either cache"
note: "Legitimate: a stored value is lost. The report's MemoryCache half leaves a small gap. Close it with a Lock round the check and the delete, and round set, delete and clear. Tried with the order forced: both caches keep the value"
commits:
  - "e9dcaf846d00915021f727b586ff68b0d502e6b8"
duplicate_of: ""
---

## Problem

One thread reads an entry that has expired. Another stores a fresh one just then.

- **Actual:** the reader deletes the fresh entry, since it deletes by key alone.
- **Expected:** the fresh entry stays.
- **Who meets it:** a busy client with several threads, very rarely: unforced, 0 of 3,000 rounds lost one. The cost is one full request, never a wrong answer.

## Evidence

```python
import time
from endpoint.cache import SQLiteCache

cache = SQLiteCache(":memory:")
cache.set("k", b"old", ttl=1)
time.sleep(1.1)
plain = cache.delete

def late(key):  # the gap between the read and the delete
    cache.set("k", b"new", ttl=60)
    plain(key)

cache.delete = late
print("get, old value:", cache.get("k"))
cache.delete = plain
print("get, value just stored:", cache.get("k"))
```

```text
get, old value: None
get, value just stored: None
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same. The second line shows `None` where `b'new'` was stored.

## Cause

`get` reads under the lock, releases it, and deletes afterwards. The script puts the other thread's `set` in that gap, by wrapping `delete`.

## Context

- **Callers:** `engine/exchange.py`
- **Same fault elsewhere:** `MemoryCache.get` has the same gap
- **Must keep working:** an expired entry is still removed
- **Useful:** none

Legacy HUNT-002/cache.sqlite-01 · local/endpoint/hunts/002/findings.md:104 · local/endpoint/hunts/002/modules/cache.sqlite.md:6

`endpoint/src/endpoint/cache/sqlite.py:63`, `SQLiteCache.get`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits e9dcaf8.

HUNT-001/U-10 · remaining.md:173 · **U-10**, `cache.sqlite`: `get` deletes an expired row by key after releasing the lock, so a value set in between is lost. Shown by forcing the order, and 3,000 unforced rounds lost none.

## Fix

Delete only the entry that was read.

```python
# SQLiteCache.get, in place of self.delete(key)
"DELETE FROM response_cache WHERE key = ? AND expires_at = ?"

# MemoryCache.get
            if self.store.get(key) is entry:
                self.store.pop(key, None)
```

- **Tried:** yes, both caches, with the order forced: the new value stays. The full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** `SQLiteCache.get` no longer calls `delete`, which only a subclass that overrides it could notice
- **Trade-offs:** `MemoryCache` keeps a gap of one step between its check and its `pop`
- **Rejected:** none

## Test

In `endpoint/tests/test_cache.py`, for both caches: store a new value after the read and before the delete, then expect it from the next `get`. The script cannot be the test, since the fixed `get` does not call `delete`: replace the lock of `SQLiteCache` with one that stores when it is first released, and the clock of `MemoryCache` with one that stores when it is read.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Unforced, on 3.14, 0 of 2,000 more rounds of two threads lost an entry.
- Tried both halves with the order forced: today both caches lose the new value, with the fix both keep it, and an expired row is still removed. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the question now names the choices, and the fix shows the `MemoryCache` half.
