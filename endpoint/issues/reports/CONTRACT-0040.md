---
id: CONTRACT-0040
title: "`Request.timeout` does not say it may be infinite"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/request.py:48-50"
symbol: "Request"
files:
  - "src/endpoint/messages/request.py"
  - "tests/test_settings.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.request-04"
question: ""
answer: ""
note: ""
commits:
  - "349038f088322f9b24d7687ad1d53ab3c1e566a0"
duplicate_of: ""
---

## Problem

`RequestOptions` and `docs/guides/reliability.md` say `math.inf` sets no limit, and that value reaches the transport unchanged. `Request`, which the writer of a transport reads, says only "Seconds to wait" and what `None` means. A transport that passes the number to a socket raises a raw `OverflowError`. Endpoint's own transport handles it in `send_kwargs` (`transports/httpx_messages.py:163-165`).

## Evidence

Run on 3.12 and 3.14:
```python
import socket
from math import inf
from endpoint import Client, RequestOptions, Response

class Mine:
    def send(self, request):
        with socket.socket() as s: s.settimeout(request.timeout)
        return Response(200, {}, b"{}", request=request)
    def close(self): pass

try: Client(host="https://a.test", transport=Mine()).request(
        "GET", "/x", dict, options=RequestOptions(timeout=inf))
except Exception as e: print(type(e).__name__, e)
```
Output:
```
OverflowError timestamp out of range for platform time_t
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:47-51`:

```python
        `None` for every other body form.
    timeout : `float` | `None`
        Seconds to wait for this request. `None` defers to the
        transport's own configuration.
    idempotency_key : `str` | `None`
```

## Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

Legacy HUNT-001/messages.request-04 · local/endpoint/hunts/001/findings.md:282 · local/endpoint/hunts/001/modules/messages.request.md:307

`endpoint/src/endpoint/messages/request.py:48-50`. `Request`, `timeout` in the docstring, lines 48-50

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.request.md:132, trace.md:196. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 349038f.

## Fix

```
    timeout : `float` | `None`
        Seconds to wait for this request. `None` defers to the
        transport's own configuration, and ``math.inf`` sets no limit.
```

**Trade-offs and behavior changes:**

None. Only the docstring changes. The full `tests` folder (1603 passed), ruff and mypy pass with it.

## Test

None can check prose. `tests/test_settings.py:194` covers the HTTPX side.

## Verified

confirmed -- `OverflowError` rerun with a socket-based transport on 3.12 and 3.14
