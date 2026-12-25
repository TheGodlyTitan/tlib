---
id: CONTRACT-0079
title: "A `Decimal` or `Fraction` timeout works for one call but crashes when given to the transport"
type: contract
severity: low
status: fixed
where: "src/endpoint/transports/httpx.py:89"
symbol: "HTTPXTransport.__init__"
files:
  - "src/endpoint/transports/httpx.py"
  - "src/endpoint/transports/async_httpx.py"
  - "tests/test_sessions.py"
depends: []
after:
  - "SECURITY-0006"
known_as:
  - "HUNT-002/transports.httpx-03"
question: ""
answer: ""
note: ""
commits:
  - "7849258fc76cf9dd24604dfd3a1271e0cf909744"
duplicate_of: ""
---

## Problem

A caller keeps the timeout as a `Decimal`, and gives it to `HTTPXTransport(timeout=...)`.

- **Actual:** the transport is made, and the first call raises a raw `TypeError` from the socket.
- **Expected:** the call works, as it does with `RequestOptions(timeout=Decimal(5))`.
- **Who meets it:** a caller whose settings hold a `Decimal`. A type checker refuses it, and it fails on the first call.

## Evidence

```python
import threading
from fractions import Fraction
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import Client, RequestOptions
from endpoint.transports import HTTPXTransport

class Server(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = f"http://127.0.0.1:{server.server_port}"

def show(label, call):
    try: print(label, "->", "sent", call())
    except Exception as exc: print(label, "->", type(exc).__name__)

for seconds in (Fraction(5, 2), Decimal(5)):
    options = RequestOptions(timeout=seconds)
    show(f"for a call,      {seconds!r}", lambda: Client(HOST).request(
        "GET", "/x", None, options=options))
    wire = HTTPXTransport(timeout=seconds)
    show(f"for a transport, {seconds!r}", lambda: Client(HOST, transport=wire).request(
        "GET", "/x", None))
```

```text
for a call,      Fraction(5, 2) -> sent None
for a transport, Fraction(5, 2) -> TypeError
for a call,      Decimal('5') -> sent None
for a transport, Decimal('5') -> TypeError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`RequestOptions` turns such a number into a `float`, since "a socket refuses a `Fraction`" (`messages/options.py:100`). The transport hands the value to HTTPX as it is.

## Context

- **Callers:** `transports/httpx.py:90` and `transports/async_httpx.py:89` build the HTTPX client
- **Same fault elsewhere:** `Client(timeout=Fraction(5, 2))` is refused with `ConfigurationError`, which is clear.
- **Must keep working:** `httpx2.Timeout(...)` and a tuple are still passed on: neither has `__float__`
- **Useful:** none

Legacy HUNT-002/transports.httpx-03 · local/endpoint/hunts/002/findings.md:145 · local/endpoint/hunts/002/modules/transports.httpx.md:274

`endpoint/src/endpoint/transports/httpx.py:89`, `HTTPXTransport.__init__`

Baseline 6d97b68b0d02. Recorded outcome open.

## Fix

Convert it in both transports.

```python
        if hasattr(type(timeout), "__float__"):
            timeout = float(timeout)  # A socket refuses a `Fraction`.
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** a call that failed now works
- **Trade-offs:** `HTTPXTransport(timeout=10**400)` raises its raw `OverflowError` when the transport is made, not at the first call
- **Rejected:** none

## Test

In `endpoint/tests/test_sessions.py`, both transports: a `Decimal` reaches the HTTPX client as a `float`, and an `httpx2.Timeout` unchanged.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: named the one number that now fails earlier.

2026-12-25. A fresh Opus checker passed it on Python 3.12.10, 3.14.3 and the oldest dependencies. With either transport reverted its two cases fail. Over about 45 values only those with __float__ that are not int or float changed. The checker's first full run had three loopback connection failures while its own socket comparison was running; the rerun was clean. Decimal inside a tuple or httpx2.Timeout still raises TypeError, as the report leaves both alone. Integrated baseline at db1bc8d34bf5c0b04dd4404df0e9185ac3bf2530: 3641 passed, 15 skipped, 2 xfailed on 3.12.10; 3655 passed, 1 skipped, 2 xfailed on 3.14.3; ruff, mypy, pyright and docstrings clean.
