# Module: ratelimit.reset

- Stage: verified
- File: endpoint/src/endpoint/ratelimit/reset.py

## ratelimit.reset-01: A fraction of a second is cut off, so the wait ends too early

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/ratelimit/reset.py:43`, `endpoint/src/endpoint/ratelimit/reset.py:47-52`. `RateLimitReset.__call__`, lines 43 and 47-52
- Files: `endpoint/src/endpoint/ratelimit/reset.py`, `endpoint/tests/test_rate_retry.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`reset` is read with `integer_header`, which drops the fraction. With `in_seconds=True`, a reset of `0.9` gives a wait of `0.0`, so every attempt is sent at once while the allowance is still spent. A fractional Unix time is cut the same way, by under a second. The method returns `float`, so nothing needs a whole number. No example client sends a fraction.

### Evidence

```python
policy = RetryPolicy(reset_after=RateLimitReset(reset="x-ratelimit-reset-after", in_seconds=True))
reply  = Response(429, {"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "0.9"})
print(policy.next_delay(1, reply))   # 0.0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/ratelimit/reset.py:42-52`:

```python
    def __call__(self, response: Response) -> float | None:
        """Return the seconds to wait, or `None` if nothing says to."""
        left  = integer_header(response, self.remaining)
        reset = integer_header(response, self.reset)
        if left is None or left > 0 or reset is None:
            return None
        if self.in_seconds:
            return max(0.0, float(reset))
        sent = read_http_date(response.headers.get("date", ""))
        now  = time() if sent is None else sent.timestamp()
        return max(0.0, reset - now)
```

### Context

- **Callers:** `RateLimitReset` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_rate_retry.py`.

### Fix

Read `reset` as a float in this module. `integer_header` stays as it is.
```python
from math import isfinite
...
        left = integer_header(response, self.remaining)
        if left is None or left > 0:
            return None
        try:
            reset = float(response.headers.get(self.reset, ""))
        except ValueError:
            return None
        if not isfinite(reset):
            return None
        if self.in_seconds:
            return max(0.0, reset)
```

**Trade-offs and behavior changes:**

Only fractional values change (`0.9` waits 0.9 s, not 0; `1000000030.9` waits 0.9 s longer). Compared old and new in both modes on empty, `soon`, `inf`, `-inf`, `nan`, `1e400`, 400 nines, `1e308`, negatives, `12.0`, ` 7 `, `1_0`, `0, 0`: no other difference. A call is not slower (1.16 to 1.00 microseconds). The full tests pass on 3.12 and 3.14; ruff and mypy pass.

### Test

`assert RateLimitReset(in_seconds=True)(Response(429, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "0.5"})) == 0.5` (fails on the snapshot).

The hunt named no test file. `endpoint/tests/test_rate_retry.py` is where tests of this code are now.

### Verified

confirmed -- a reset of 0.9 waits 0.0; with the fix 0.9, and the suite passes

## ratelimit.reset-02: No test pins when it waits, or that the wait is never negative

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/ratelimit/reset.py:44`, `endpoint/src/endpoint/ratelimit/reset.py:47`, `endpoint/src/endpoint/ratelimit/reset.py:52`. `RateLimitReset.__call__`, lines 44, 47 and 52
- Files: `endpoint/tests/test_rate_retry.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The tests use `remaining` of `0` and `4`, and check past resets only through `next_delay`, which clamps at zero itself. So a change that waits with one request left, ignores a negative `remaining`, or returns a negative wait to a direct caller passes the whole suite.

### Evidence

Mutations 3, 4, 6 and 9 below survive.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 46 | `left > 0` -> `left > 1` | full `tests` | survived | ratelimit.reset-02 |
| 4 | 46 | `left > 0` -> `left != 0` | full `tests` | survived | ratelimit.reset-02 |
| 6 | 49 | `max(0.0, float(reset))` -> `float(reset)` | full `tests` | survived | ratelimit.reset-02 |
| 9 | 52 | `max(0.0, reset - now)` -> `reset - now` | full `tests` | survived | ratelimit.reset-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/ratelimit/reset.py:43-52`:

```python
        """Return the seconds to wait, or `None` if nothing says to."""
        left  = integer_header(response, self.remaining)
        reset = integer_header(response, self.reset)
        if left is None or left > 0 or reset is None:
            return None
        if self.in_seconds:
            return max(0.0, float(reset))
        sent = read_http_date(response.headers.get("date", ""))
        now  = time() if sent is None else sent.timestamp()
        return max(0.0, reset - now)
```

### Context

- **Callers:** `RateLimitReset` is not used elsewhere in the package by name. Found by searching for the name.
- **Related findings:** ratelimit.reset-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_rate_retry.py`.

### Fix

Add to `tests/test_rate_retry.py`:
```python
def test_only_a_spent_allowance_waits():
    def wait(left, reset="12", **kw):
        return RateLimitReset(**kw)(Response(429, {
            "x-ratelimit-remaining": left, "x-ratelimit-reset": reset,
            "date": "Sun, 09 Sep 2001 01:46:40 GMT"}))
    assert wait("1", in_seconds=True) is None
    assert wait("-1", in_seconds=True) == 12
    assert wait("0", "-5", in_seconds=True) == 0
    assert wait("0", "999999990") == 0
```

**Trade-offs and behavior changes:**

None. A test only; it passes on the snapshot and with the fix of ratelimit.reset-01.

### Test

The test above fails on each of the four mutations.

### Verified

confirmed -- mutations 3, 4, 6 and 9 pass the full suite and fail the test, also with reset-01 applied

## Considered

- A reset already past gives `0.0`, so the retry is immediate. The tests expect it, and `Date` and the reset come from the same server.
- Timestamp mode given a "seconds from now" value waits `0`. That is what `in_seconds` is for, and the docstring says so.
- It also answers for a 503 with a spent allowance, and a far reset then ends the call. The next request would be refused anyway.
- The three default header names are written here, in `reading` and in `tracker`. They are public defaults that a reader wants to see in each signature.
- A huge `Date` value raises `OverflowError` from `read_http_date`. Already messages.response-03.

Every mutation tried is in `../original/modules/ratelimit.reset.md`.

## Minor

- none

## Unproven

- none
