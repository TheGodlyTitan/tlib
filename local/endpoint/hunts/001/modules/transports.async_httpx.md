# Module: transports.async_httpx

- Stage: verified
- File: endpoint/src/endpoint/transports/async_httpx.py

## transports.async_httpx-01: No test shows that the async transport installs the log filter

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/transports/async_httpx.py:83`. `AsyncHTTPXTransport.__init__`, line 83
- Files: `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Removing `watch_log()` passes every test, because a blocking transport made earlier in the same process has already added the filter. In a program that only uses `AsyncClient`, query API keys would be logged.

### Evidence

Mutation 22 survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 22 | 83 | `'watch_log()' -> 'pass'` | related, then full `tests` | survived | async_httpx-01 |
| 29 | 104 | `'with translate_errors(request), hide_queries():\n            ' -> 'with translate_errors(request):\n        '` | related, then full `tests` | survived | httpx-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/transports/async_httpx.py:82-84`:

```python
            options["cookies"] = fixed_jar(options.get("cookies"))
        watch_log()
        self.owns_client = client is None
```

### Context

- **Callers:** `AsyncHTTPXTransport` is used at `endpoint/src/endpoint/clients/async_client.py:46`, `endpoint/src/endpoint/transports/async_httpx.py:124`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_transports.py`, `endpoint/tests/test_httpx_mock.py`, `endpoint/tests/test_sessions.py`, `endpoint/tests/test_settings.py`.

### Fix

Add the test. No source change.

**Trade-offs and behavior changes:**

None; one test, passes on the current code and fails on the mutant (run). It removes the filter and the transport adds it back.

### Test

```python
@pytest.mark.parametrize("kind", [HTTPXTransport, AsyncHTTPXTransport])
def test_each_transport_adds_the_log_filter(kind):
    logger = logging.getLogger("httpx2")
    logger.removeFilter(FILTER)
    transport = kind()
    assert FILTER in logger.filters
    closed = transport.close()
    if closed is not None:
        asyncio.run(closed)
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it

## Considered

- `__init__` is nearly the same in the two transports. The client types and refusals differ, and I-034 (repeated request logic) is closed.
- `timeout=None` means 30 seconds, not no limit. The docstring says so.
- `self.client = client or ...` uses truth, not `is None`. `httpx2` clients define neither `__bool__` nor `__len__`.
- A stream read after its transport closed raises `TransportError` (checked), so it stays inside `EndpointError`.

- The dropped query with client `params` is httpx_messages-01. The missing stream log test is httpx-01.

Every mutation tried is in `../original/modules/transports.async_httpx.md`.

## Minor

- none

## Unproven

- none
