# Module: transports.httpx

- Stage: verified
- File: endpoint/src/endpoint/transports/httpx.py

## transports.httpx-01: No test checks that a streamed call's query stays out of the log

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/transports/httpx.py:102`, `endpoint/src/endpoint/transports/async_httpx.py:104`. `HTTPXTransport.stream`, line 102 (also `AsyncHTTPXTransport.stream`, `async_httpx.py` line 104)
- Files: `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Removing `hide_queries()` from either `stream` passes every test. HTTPX would then log query API keys of streamed calls. `docs/guides/authentication.md` promises it does not.

### Evidence

Mutations 12 and 29 survived the full `tests` folder. `test_no_log_shows_a_query_or_a_password` makes whole calls only.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 12 | 102 | `'with translate_errors(request), hide_queries():\n            ' -> 'with translate_errors(request):\n        '` | related, then full `tests` | survived | httpx-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/transports/httpx.py:101-103`:

```python
        check_open(self.client)
        with translate_errors(request), hide_queries():
            built = self.client.build_request(**send_kwargs(request))
```

`endpoint/src/endpoint/transports/async_httpx.py:103-105`:

```python
        check_open(self.client)
        with translate_errors(request), hide_queries():
            built = self.client.build_request(**send_kwargs(request))
```

### Context

- **Callers:** `HTTPXTransport` is used at `endpoint/src/endpoint/clients/client.py:51`, `endpoint/src/endpoint/transports/httpx.py:121`; `AsyncHTTPXTransport` is used at `endpoint/src/endpoint/clients/async_client.py:46`, `endpoint/src/endpoint/transports/async_httpx.py:124`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_transports.py`, `endpoint/tests/test_httpx_mock.py`, `endpoint/tests/test_sessions.py`, `endpoint/tests/test_settings.py`.

### Fix

Add the test. No source change.

**Trade-offs and behavior changes:**

None; one test, passes on the current code and fails on each mutant (run).

### Test

```python
@pytest.mark.parametrize("path", ["/get", "/status/404"])
def test_no_log_shows_the_query_of_a_stream(mode, server, caplog, path):
    async def go():
        async with AWAITED.client(host=server.url) as api:
            opened = await api.request("GET", path, AWAITED.stream, params={"private": "s3cr3t"})
            await opened.read()

    with caplog.at_level(logging.DEBUG, logger="httpx2"):
        try:
            if mode is AWAITED:
                asyncio.run(go())
            else:
                with BLOCKING.client(host=server.url) as api:
                    api.request("GET", path, BLOCKING.stream, params={"private": "s3cr3t"}).read()
        except HTTPStatusError:
            pass
    assert caplog.records
    assert "s3cr3t" not in caplog.text
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it, for each of the two transports

## Considered

- `__init__` is nearly the same in the two transports. The client types and refusals differ, and I-034 (repeated request logic) is closed.
- `timeout=None` means 30 seconds, not no limit. The docstring says so.
- `self.client = client or ...` uses truth, not `is None`. `httpx2` clients define neither `__bool__` nor `__len__`.
- A stream read after its transport closed raises `TransportError` (checked), so it stays inside `EndpointError`.

- A lent client's `params` breaking the query is httpx_messages-01, and cookies reaching other hosts is sent_cookies-01.

Every mutation tried is in `../original/modules/transports.httpx.md`.

## Minor

- none

## Unproven

- none
