# Examples

> **Disclaimer:** This is an independently developed, unofficial Python SDK for the Scrydex API. It is not affiliated with, endorsed by, or maintained by Scrydex.

One file per capability. Each one runs:

```bash
export SCRYDEX_API_KEY=...
export SCRYDEX_TEAM_ID=...
python examples/01_get_a_record.py
```

## These cost real credits

**On a cold cache, every example below sends real requests against your
account.** The amounts are small and they are listed per file, but they are
not zero, and a 404 bills the same as a hit.

Before you run any of them:

1. **Set the credit cap on your Scrydex account.** See
   [guide/usage.md](../guide/usage.md).
2. Run them in the order below. The cache is on by default, so later
   examples read what earlier ones paid for.
3. Run them twice. The second run should cost nothing, and
   `03_cache.py` is the one that proves it.

| File | What it shows | Cold-cache cost |
|---|---|---|
| [`01_get_a_record.py`](01_get_a_record.py) | `get()`, `fetch()`, `fallback=False` | 2 credits |
| [`02_walk_a_collection.py`](02_walk_a_collection.py) | `all()`, pages, `by_expansion()` | 5 credits |
| [`03_cache.py`](03_cache.py) | tiers, stats, clearing, the second read | 1 credit |
| [`04_usage_and_budgets.py`](04_usage_and_budgets.py) | reports, plans, features, budgets | 0 credits |
| [`05_error_handling.py`](05_error_handling.py) | the hierarchy, and the free refusals | 1 credit |
| [`06_configuration.py`](06_configuration.py) | precedence, files, `ConfigError` | 0 credits |

## How they are written

Every example is the same shape:

```python
async def main(client: Scrydex) -> None:
    ...                      # reads only. Nothing here spends a credit
                             # against a populated cache.

if __name__ == "__main__":
    asyncio.run(_run())      # builds a real client from the environment
```

That split is not decoration. `main()` is written so that **everything it
does can be served from a populated cache**, and the test suite runs all six
`main()` functions against the committed fixture corpus with a transport
that fails if it is called — which is how "these examples cost nothing on a
warm cache" is proven rather than claimed. See
`tests/replay/test_examples.py`.

A few functions in `04` and `05` are marked as sending a request and are
**not** called by `main()`. They are there to be read, and to be called
deliberately if you want them.
