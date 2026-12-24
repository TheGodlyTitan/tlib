# Module: ratelimit.tracker

- Stage: verified
- File: endpoint/src/endpoint/ratelimit/tracker.py

## ratelimit.tracker-01: No test checks that a newer reading replaces the old one

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/ratelimit/tracker.py:53-54`. `RateLimitTracker.__call__`, lines 53-54
- Files: `endpoint/tests/test_ratelimit.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The class promises "the latest allowance reading". The tests give a tracker only one known reading. A tracker that kept the first one for ever passes the whole suite, and its user would never see the allowance fall.

### Evidence

`if reading.is_known:` -> `if reading.is_known and not self.current.is_known:` survives the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 11 | 53 | only the first known reading kept | full `tests` | survived | ratelimit.tracker-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/ratelimit/tracker.py:52-55`:

```python
        )
        if reading.is_known:
            self.current = reading

```

### Context

- **Callers:** `RateLimitTracker` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_ratelimit.py`.

### Fix

Add to `tests/test_ratelimit.py`:
```python
def test_a_later_reading_replaces_an_earlier_one():
    tracker = RateLimitTracker()
    for left in ("9", "8"):
        tracker(Response(200, {"x-ratelimit-remaining": left}))
    assert tracker.current.remaining == 8
```

**Trade-offs and behavior changes:**

None. A test only; it passes on the snapshot.

### Test

The test above fails on the mutation.

### Verified

confirmed -- the mutation passes the full suite and fails the test

## Considered

- `tracker.remaining` is a header name while `tracker.current.remaining` is a count. `RateLimitReset` names its settings the same way, and comparing the name with a number fails loudly.
- A reading with `remaining` only replaces a fuller earlier one, so `current.limit` can become `None`. Mixing two responses would report a state no response had.
- No lock. The docstring and `docs/observers.md` say the latest to land wins.
- The text of a reading with no limit is ratelimit.reading-01.

Every mutation tried is in `../original/modules/ratelimit.tracker.md`.

## Minor

- none

## Unproven

- none
