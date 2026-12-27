---
id: CONTRACT-0082
title: "A transport takes `inf`, NaN or a negative timeout, and the blocking one then fails with a raw error"
type: contract
severity: low
status: fixed
where: "src/endpoint/transports/httpx.py:97"
symbol: "HTTPXTransport.__init__"
files:
  - "src/endpoint/transports/httpx.py"
  - "src/endpoint/transports/async_httpx.py"
  - "tests/test_sessions.py"
depends: []
after:
  - "CONTRACT-0079"
known_as:
  - "submission/ep17/sessions/transport-timeout-unchecked"
question: "Should a transport read its timeout as a client does? Recommended: read `math.inf` as no limit (HTTPX `None`), and refuse zero, negative and NaN numbers with `ConfigurationError`. It refuses a transport that is made today but cannot complete a blocking call."
answer: "Apply the recommendation. (Owner, 2026-12-26)"
note: ""
commits:
  - "155ff1a9204681d42725cd80b7eb393982b692e3"
duplicate_of: ""
---

## Problem

`HTTPXTransport(timeout=math.inf)` is made, and every call raises a raw `OverflowError`. `-1` and `math.nan` raise a raw `ValueError`.

- **Expected:** as on `Client` and `RequestOptions`, where `math.inf` is no limit and `-1` and NaN are refused with an Endpoint error.

## Evidence

Against a loopback `ThreadingHTTPServer`, `Client(HOST, transport=HTTPXTransport(timeout=v)).request("GET", "/x", None)`, and the awaited twin:

| `v` | blocking | async |
|---|---|---|
| `math.inf` | `OverflowError` | sent |
| `10**20` | `OverflowError` | sent |
| `math.nan` | `ValueError` | `ValueError` |
| `-1` | `ValueError` | `EndpointTimeoutError` |
| `0` | `TransportError` | `EndpointTimeoutError` |

The same on 3.14 and 3.12 with the newest dependencies, and on 3.12 with the oldest. `Decimal` forms of these behave the same since CONTRACT-0079.

## Cause

The transport gives the number to HTTPX unchecked. A per-call timeout turns infinity into `None` (`transports/httpx_messages.py:217`); the transport's own does not.

## Context

- **Callers:** `transports/httpx.py` and `transports/async_httpx.py`, in `__init__`
- **Must keep working:** `None`, a tuple and `httpx2.Timeout`
- **Related:** CONTRACT-0074 covers enormous numbers given to a client or a call, not to a transport

## Fix

Not tried.

## Test

In `tests/test_sessions.py`, both transports: `math.inf` waits without limit, and `-1` and NaN are refused.

## Verified

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. Reproduced from the evidence at f513489. The new test failed before the change and passes after it on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. The full suite, mypy, pyright, ruff, the coverage gate and the package check pass on the finished branch, but for TEST-0119 with the oldest dependencies. Checked by the session that made the change, not by a separate checker.
