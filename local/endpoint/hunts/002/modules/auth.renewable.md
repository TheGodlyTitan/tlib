# Module: auth.renewable

- Stage: verified
- File: endpoint/src/endpoint/auth/renewable.py

## auth.renewable-01: A timeout while renewing a token is reported as the call's deadline

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/auth/renewable.py:42-45`, `RenewableAuth.refresh`; `endpoint/src/endpoint/engine/attempts.py:74-77` and `endpoint/src/endpoint/engine/attempts.py:119-126`, `open_attempts`
- Files: `endpoint/src/endpoint/auth/renewable.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

`refresh` fetches a token through another Endpoint client, and that request times out. On a client with a `deadline` and no `timeout`, the caller gets `DeadlineExceededError`, which the docstring of `refresh` does not mention.

- **Actual:** `DeadlineExceededError: ... did not finish within 30s`, even when far less time has passed.
- **Expected:** The docstring says "What it raises reaches the caller", and names a repeat by a retry policy as the only exception.
- **Who meets it:** An auth whose `refresh` uses an Endpoint client, on a client with a deadline, when the token server is slow. The original error is still the `__cause__`. An `except TransportError` misses it. Low: the call fails either way, and the fix is wording.

### Evidence

```python
import asyncio, time
from endpoint import AsyncClient, Client, EndpointTimeoutError
from endpoint.testing import AsyncMockTransport, MockTransport, Route

class Token:
    """Renewed through another Endpoint client, which timed out."""
    def apply(self, request): return request
    def refresh(self, response):
        raise EndpointTimeoutError("POST https://id.test/token timed out")

for options in ({}, {"deadline": 30}, {"deadline": 30, "timeout": 5}):
    for kind, mock in ((Client, MockTransport), (AsyncClient, AsyncMockTransport)):
        wire = mock([Route.json("GET", "/me", {}, 401)])
        api  = kind("https://a.test", transport=wire, auth=Token(), **options)
        began = time.monotonic()
        try:
            call = api.request("GET", "/me", dict)
            if kind is AsyncClient: asyncio.run(call)
        except Exception as error:
            print(options, kind.__name__, type(error).__name__, "|", error, "| within a second:", time.monotonic() - began < 1)
```

```text
{} Client EndpointTimeoutError | POST https://id.test/token timed out | within a second: True
{} AsyncClient EndpointTimeoutError | POST https://id.test/token timed out | within a second: True
{'deadline': 30} Client DeadlineExceededError | GET https://a.test/me did not finish within 30s, after 1 attempt(s) | within a second: True
{'deadline': 30} AsyncClient DeadlineExceededError | GET https://a.test/me did not finish within 30s, after 1 attempt(s) | within a second: True
{'deadline': 30, 'timeout': 5} Client EndpointTimeoutError | POST https://id.test/token timed out | within a second: True
{'deadline': 30, 'timeout': 5} AsyncClient EndpointTimeoutError | POST https://id.test/token timed out | within a second: True
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

### Cause

`open_attempts` sets `is_cut` when the deadline is shorter than the timeout, or there is no timeout (`endpoint/src/endpoint/engine/attempts.py:75`). It then takes any `EndpointTimeoutError` of that attempt for one the deadline caused (`:119-126`). `follow_hops` runs `refresh` inside the attempt, so its error counts too.

### Context

- **Known as U-44**, now run.
- **Callers:** none depend on the wording.
- **Same fault elsewhere:** blocking and async are the same. An error that is not an `EndpointTimeoutError` arrives unchanged; so does an `httpx2` error from the guide's own `httpx2.post` example.
- **Must keep working:** `test_a_timeout_under_a_deadline_is_a_deadline_error` in `endpoint/tests/test_reliability.py:320` needs a timeout under a deadline to be a deadline error at once, with the clock standing still.
- **Useful:** `test_a_timeout_shorter_than_the_deadline_is_a_timeout_error`, in the same file, shows the case that stays an `EndpointTimeoutError`.

### Fix

Say it in the docstring of `refresh`.

```text
One client runs it once at a time, and calls refused meanwhile use
what it renewed. What it raises reaches the caller, with two
exceptions. A `TransportError` counts as a failed attempt, which a
retry policy may repeat. An `EndpointTimeoutError` becomes the cause
of a `DeadlineExceededError` where the call's deadline is shorter
than its timeout, or it has no timeout.
```

- **Tried:** no; wording only.
- **Behavior changes:** none
- **Trade-offs:** the message still says the call did not finish within its deadline when only the renewal timed out.
- **Rejected:** changing `open_attempts` to tell the two timeouts apart: the error does not say where it came from, so it needs a new marker passed from `follow_hops`, for a rare case whose cause is already attached.

### Test

None for the wording.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown. Read `open_attempts`: the condition in the new wording is the one it tests.
- Worth fixing although only wording: the docstring promises that the error reaches the caller, and an author who catches it there will miss it.

## Checked

- Every problem looked at here became a finding or proved wrong.
