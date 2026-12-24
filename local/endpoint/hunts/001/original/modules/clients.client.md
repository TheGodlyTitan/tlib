# clients.client
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Each row ran the full `tests` folder with `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 41 | 68 | cache check removed | tests | caught | |
| 42 | 80 | `close` not idempotent | tests | caught | |
| 43 | 83 | transport left open | tests | caught | |
| 44 | 82 | not marked closed | tests | caught | |
| 45 | 198 | `__exit__` does not close | tests | caught | |
| 46 | 188 | `follow` drops the error map | tests | caught | |
| 47 | 155 | `request` drops the error map | tests | caught | |
| 48 | 152 | `request` drops `params` | tests | caught | |
| 49 | 152 | `request` drops `headers` | tests | caught | |
| 50 | 153 | `request` drops `options` | tests | caught | |
| 51 | 153 | `request` drops `media_type` | tests | caught | |

## Considered and kept
- auth.renewable-E1 is clients.checks-01. cache.cache-E1 is clients.checks-02, which also changes one line of `check_cache`.
- `check_cache` looks only at `get`. A cache with an awaited `set` and a plain `get` is not a plausible object.
- `closed` is set before `transport.close()`, so a failed close is not retried. The documented promise is that a second call does nothing.
- `request` and `follow` repeat their twins in `async_client`. One body cannot both block and await.

## Unproven
None.
