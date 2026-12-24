# cache.memory
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 33 | Never expire on read | related | caught | `test_an_expired_entry_is_removed_when_it_is_read` |
| 2 | 33 | `>` to `>=` | related | caught | `test_an_entry_lives_for_its_time_and_no_longer` |
| 3 | 34 | Do not remove the expired entry | related | caught | `test_an_expired_entry_is_removed_when_it_is_read` |
| 4 | 34 | `pop(key, None)` to `del` | related | caught | `test_two_threads_may_expire_the_same_entry` |
| 5 | 47 | `ttl or self.default_ttl` | related | caught | `test_zero_seconds_means_no_limit` |
| 6 | 48 | Zero seconds expires at once | related | caught | same test |
| 7 | 48 | `time.monotonic()` to `time.time()` in `set` | full | survived | The test clock makes the two the same. With the mutation, a wall clock step would only drop or keep an entry, and a kept one is still revalidated |
| 8 | 52 | `delete` raises on a missing key | related | caught | `test_an_entry_is_kept_replaced_and_removed` |
| 9 | 57 | `clear` does nothing | related | caught | `test_clearing_removes_every_entry` |
| 10 | 60 | `__len__` returns 0 | related | caught | `test_client.py` |

## Considered and kept
- Expired entries nothing reads again stay in memory. The class says the store grows without limit, which is true.
- `__len__` makes an empty store false (`bool(MemoryCache())` is `False`). The library tests `cache is None` or `is not None`, and no example or page writes `cache or ...`.
- `get` may remove a value another thread has just set, between its read and its `pop`. The cost is one full request.
- No lock: each step is one dictionary operation, and `test_threads_may_share_one_store` covers it.
- `SQLiteCache` has no `__len__`. `__len__` is not part of the protocol.

## Unproven
None.
