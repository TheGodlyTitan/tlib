# Module: ratelimit.reading

- Stage: verified
- File: endpoint/src/endpoint/ratelimit/reading.py

## ratelimit.reading-01: A reading with no limit prints as `9/None requests remaining`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/ratelimit/reading.py:80-83`. `RateLimit.__str__`, lines 80-83
- Files: `endpoint/src/endpoint/ratelimit/reading.py`, `endpoint/tests/test_ratelimit.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`is_known` needs only `remaining`. An API that sends `remaining` and no limit gives `9/None requests remaining`. `str(RateLimitTracker())` shows the same text, because it prints `current`.

### Evidence

`print(str(RateLimit.read(Response(200, {"x-ratelimit-remaining": "9"}))))` prints `9/None requests remaining`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 16 | 96 | `int(float(raw))` -> `round(float(raw))` | full `tests` | survived | No test or docstring says how `1.9` is cut. Only `600.0` is promised. The place where cutting hurts is ratelimit.reset-01 |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/ratelimit/reading.py:79-84`:

```python

    def __str__(self) -> str:
        if not self.is_known:
            return "rate limit unknown"
        return f"{self.remaining}/{self.limit} requests remaining"

```

### Context

- **Callers:** `RateLimit` is used at `endpoint/src/endpoint/ratelimit/reading.py:42`, `endpoint/src/endpoint/ratelimit/tracker.py:41`, `endpoint/src/endpoint/ratelimit/tracker.py:47`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_ratelimit.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_rate_retry.py`.

### Fix

```python
        of = "" if self.limit is None else f"/{self.limit}"
        return f"{self.remaining}{of} requests remaining"
```

**Trade-offs and behavior changes:**

The text changes only when `limit` is `None` (`9 requests remaining`). Compared with a full, an unknown and a zero reading: all the same. The full tests pass on 3.12 and 3.14; ruff and mypy pass.

### Test

`assert str(RateLimit(remaining=9)) == "9 requests remaining"` (fails on the snapshot, passes with the fix).

The hunt named no test file. `endpoint/tests/test_ratelimit.py` is where tests of this code are now.

### Verified

confirmed -- prints `9/None requests remaining` on 3.12 and 3.14

## Considered

- `integer_header` goes through `float`, so it rounds integers above 2**53 (`9007199254740993` reads as `...992`). It reads counts and Unix times, which are far smaller. Going through `float` is what accepts `600.0`.
- `integer_header` also takes `1_0` and ` 7 `. No API sends a wrong number this way.
- A fractional `remaining` such as `0.5` reads as `0`. Less than one request is left, so "exhausted" is right.
- `integer_header` sits in `ratelimit` though `examples/github/errors.py` and the errors guide use it in error rules. Both use it on a rate-limit header.
- `read` runs on every response through the tracker. One tracker call takes about 4 microseconds. No change needed.

Every mutation tried is in `../original/modules/ratelimit.reading.md`.

## Minor

- none

## Unproven

- none
