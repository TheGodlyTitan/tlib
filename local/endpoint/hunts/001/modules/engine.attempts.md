# Module: engine.attempts

- Stage: verified
- File: endpoint/src/endpoint/engine/attempts.py

## engine.attempts-01: A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/attempts.py:109-113`. `open_attempts`, lines 109-113
- Files: `endpoint/src/endpoint/engine/attempts.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From errors.transport-E2 (this fault). `yield reply.read` for a rejected stream is outside the deadline check. A stalled error body raises `EndpointTimeoutError`, though `docs/guides/reliability.md` and the docstring say a deadline that passes raises `DeadlineExceededError`.

### Evidence

```python
import httpx2
from endpoint import Client, RequestOptions, Stream
from endpoint.transports import HTTPXTransport

class Body(httpx2.SyncByteStream):
    def __iter__(self):
        raise httpx2.ReadTimeout("stalled")
        yield

class Api(Client): HOST = "https://api.test"
api = Api(transport=HTTPXTransport(client=httpx2.Client(
    transport=httpx2.MockTransport(lambda r: httpx2.Response(500, stream=Body())))))
for kind in (Stream, dict):
    try: api.request("GET", "/x", kind, options=RequestOptions(deadline=5))
    except Exception as exc: print(kind.__name__, type(exc).__name__)
```
```
Stream EndpointTimeoutError
dict DeadlineExceededError
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/attempts.py:108-114`:

```python
        if delay is None:
            if reply is not None and head is not None:
                if not (isinstance(reply, Response)
                        or call.accepts(head.status_code)):
                    return (yield reply.read)  # type: ignore[no-any-return]
                return reply
            if expires is not None and (
```

### Context

- **Callers:** `open_attempts` is used at `endpoint/src/endpoint/engine/exchange.py:59`, `endpoint/src/endpoint/engine/exchange.py:75`, `endpoint/src/endpoint/engine/exchange.py:81`. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.transport-E2, below.

**errors.transport-E2, seen from `errors.transport`: A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError`**

`docs/guides/reliability.md` says an attempt the deadline cut short raises `DeadlineExceededError`. For a stream with a rejected status, `open_attempts` reads the error body with `yield reply.read`, outside the `except TransportError` and the `is_cut` check. A stalled body then raises `EndpointTimeoutError`, and the status error is lost.

Verdict: confirmed -- reproduced over a socket on 3.12 and 3.14; already covered

`serve` is the helper in errors.transport-01. No `timeout` is set, so only the deadline limits the call.
```python
url = serve(b"HTTP/1.1 500 Oops\r\nContent-Length: 10\r\n\r\nabc", 3)
with Client(host=url) as api:
    show("D", lambda: api.request("GET", "/x", Stream, options=RequestOptions(deadline=0.5)))
```
```
D -> EndpointTimeoutError | cause: ReadTimeout | GET http://127.0.0.1:N/x timed out
```

### Fix

**The verifier's correction. It wins over the first proposal below:**

The fix repeats the message and the deadline test. Let the failure fall into the check that follows instead. In `open_attempts`:
```python
if reply is not None and head is not None:
    if (isinstance(reply, Response)
            or call.accepts(head.status_code)):
        return reply
    try:
        return (yield reply.read)  # type: ignore[no-any-return]
    except TransportError as exc:
        failure = exc
        now     = time.monotonic()
```
`TransportError`, not only the timeout, so a stream follows the same rule as a whole response: any failure once the deadline has passed is a `DeadlineExceededError`. A shorter `timeout`, or no deadline, still gives `EndpointTimeoutError`. Tested alone: `tests` and `examples` pass.

**First proposal:**

```python
                    try:
                        return (yield reply.read)  # type: ignore[no-any-return]
                    except EndpointTimeoutError as exc:
                        if expires is None or not (
                            is_cut or time.monotonic() >= expires
                        ):
                            raise
                        raise DeadlineExceededError(
                            f"{call.request} did not finish within "
                            f"{call.deadline}s, after {attempt} attempt(s)",
                        ) from exc
```
Tested: full suite, ruff, mypy pass. Both lines of the script then say `DeadlineExceededError`.

**Trade-offs and behavior changes:**

Code that catches `TransportError` no longer catches this case, as for every other deadline. Without a deadline, or with a shorter `timeout`, nothing changes. Runs only for a rejected stream.

### Test

The script above as a test, in both modes.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14, over a mock and a real socket; a smaller fix gives the same result

## Considered

- errors.transport-E2 (now engine.attempts-01): confirmed, it is engine.attempts-01.
- A rejected stream whose body fails in transit after the last attempt raises `TransportError` and not the status error. A whole response that fails mid-body does the same.
- The retry policy asks with a stream's body unread. Known, recorded in the decisions.
- `DeadlineExceededError` is not a `TransportError`, so one raised by `limit_timeout` on a later hop is not retried.

Every mutation tried is in `../original/modules/engine.attempts.md`.

## Minor

- none

## Unproven

- none
