# Module: transports.log_filter

- Stage: verified
- File: endpoint/src/endpoint/transports/log_filter.py

## transports.log_filter-01: No test checks that the filter is added once

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/transports/log_filter.py:51`, `endpoint/src/endpoint/transports/log_filter.py:45`. `watch_log`, line 51, and `FILTER`, line 45
- Files: `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Adding `URLFilter()` instead of `FILTER` passes every test. Each new transport would then add one more filter to a process-wide logger, for good.

### Evidence

Mutation 66 survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 66 | 51 | `'addFilter(FILTER)' -> 'addFilter(URLFilter())'` | related, then full `tests` | survived | log_filter-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/transports/log_filter.py:44-46`:

```python

FILTER = URLFilter()
"""The one instance, which a logger accepts once however often it is added."""
```

`endpoint/src/endpoint/transports/log_filter.py:50-52`:

```python
    """Add the filter to HTTPX's logger."""
    logging.getLogger("httpx2").addFilter(FILTER)

```

### Context

- **Callers:** `watch_log` is used at `endpoint/src/endpoint/transports/async_httpx.py:83`, `endpoint/src/endpoint/transports/httpx.py:84`; `FILTER` is not used elsewhere in the package by name. Found by searching for the name.

### Fix

Add the test. No source change.

**Trade-offs and behavior changes:**

None; one test, passes on the current code and fails on the mutant (run).

### Test

```python
def test_many_transports_add_one_log_filter():
    logger = logging.getLogger("httpx2")
    HTTPXTransport().close()
    before = len(logger.filters)
    HTTPXTransport().close()
    assert len(logger.filters) == before
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it

## Considered

- The filter is on the `httpx2` logger only. httpx2 logs through that one name (`_client.py`; `alias_httpx()` does not change it).
- `httpcore` and `hpack` `DEBUG` logs can show headers. `docs/guides/authentication.md` says so.
- `hide_queries` also hides user information, though its name says queries. The module docstring says both.

Every mutation tried is in `../original/modules/transports.log_filter.md`.

## Minor

- none

## Unproven

- none
