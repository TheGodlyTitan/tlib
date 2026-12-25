---
id: CONTRACT-0034
title: "`TransportError` docstring says no response arrived and the cause is always kept"
type: contract
severity: low
status: fixed
where: "src/endpoint/errors/transport.py:14-18"
symbol: "TransportError"
files:
  - "src/endpoint/errors/transport.py"
  - "docs/reference.md"
  - "tests/test_transports.py"
depends: []
after: []
known_as:
  - "HUNT-001/errors.transport-01"
question: ""
answer: ""
note: ""
commits:
  - "cab07150b15043076ffde1ac68233f84388da6a9"
duplicate_of: ""
---

## Problem

The docstring says the call "failed before a response arrived". It is also raised after the status and headers arrived: a cut body, whole or streamed. A caller who trusts the text may think the server never acted, and send a `POST` again. The docstring also says the transport's error "stays available as `__cause__`". `translate_errors` raises `from None` for a `LocalProtocolError`, so there is no cause. `docs/guides/extending.md` already allows that for header text; the public docstring does not.

## Evidence

Python 3.12 and 3.14, httpx2 2.18.1. Script:
```python
import socket, threading, time
from endpoint import Client, Stream

def serve(reply, hold):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen()
    def run():
        while True:
            c, _ = s.accept()
            def one(c=c):
                c.recv(65536); c.sendall(reply); time.sleep(hold); c.close()
            threading.Thread(target=one, daemon=True).start()
    threading.Thread(target=run, daemon=True).start()
    return f"http://127.0.0.1:{s.getsockname()[1]}"

def show(label, call):
    try:
        call(); print(label, "-> no error")
    except Exception as e:
        print(label, "->", type(e).__name__, "| cause:", type(e.__cause__).__name__, "|", e)

with Client(host=serve(b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\nabc", 0)) as api:
    show("A cut body, whole", lambda: api.request("GET", "/x", bytes))
    stream = api.request("GET", "/x", Stream)
    print("B stream head arrived: status", stream.response.status_code)
    show("B cut body, stream read", stream.read)

with Client(host=serve(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n", 1), timeout=0.5) as api:
    show("C", lambda: api.request("GE T", "/x", bytes))
```
Output (ports shortened):
```
A cut body, whole -> TransportError | cause: RemoteProtocolError | GET http://127.0.0.1:N/x failed: peer closed connection without sending complete message body (received 3 bytes, expected 10)
B stream head arrived: status 200
B cut body, stream read -> TransportError | cause: RemoteProtocolError | GET http://127.0.0.1:N/x failed: peer closed connection without sending complete message body (received 3 bytes, expected 10)
C -> TransportError | cause: NoneType | GE T http://127.0.0.1:N/x failed: it is not valid HTTP
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/errors/transport.py:13-19`:

```python
class TransportError(EndpointError):
    """The network call failed before a response arrived.

    Wraps the underlying transport's own error, which stays available as
    `__cause__`.
    """

```

## Context

- **Callers:** `TransportError` is used at `endpoint/src/endpoint/engine/attempts.py:71`, `endpoint/src/endpoint/engine/attempts.py:79`, `endpoint/src/endpoint/engine/hops.py:95`, `endpoint/src/endpoint/errors/transport.py:21`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_reliability.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_transports.py`.

Legacy HUNT-001/errors.transport-01 · local/endpoint/hunts/001/findings.md:257 · local/endpoint/hunts/001/modules/errors.transport.md:6

`endpoint/src/endpoint/errors/transport.py:14-18`, `endpoint/docs/reference.md:141`. `TransportError` docstring, lines 14-18; copied to `docs/reference.md` line 141

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/errors.transport.md:5, trace.md:168. Raised medium, verdict revised, first check passed, changes src+docs, side effect -. Converted scope is historical. Legacy commits cab0715.

## Fix

**The verifier's correction. It wins over the first proposal below:**

Severity low. The old text does not say the server never acted, and a timeout already leaves that open. No example decides a repeat from it, and the retry policy does not read it. `docs/guides/errors.md` says "No usable response arrived", which is right.

**First proposal:**

In `errors/transport.py`:
```python
class TransportError(EndpointError):
    """The request could not be sent, or its response did not fully arrive.

    The server may have acted on it, and a stream may raise this after its
    status. The underlying transport's own error is usually `__cause__`; it
    is left out where its text may quote a header.
    """
```
In `docs/reference.md`, the `TransportError` row: "The request could not be sent, or its response did not fully arrive." In a copy with both edits the full suite gave 1603 passed, 1 skipped; ruff and `lint_docs.py` were clean.

**Trade-offs and behavior changes:**

Text only. No change to behaviour or to the public interface.

## Test

None needed for the wording. `tests/test_transports.py` already covers the cut-body case.

## Verified

revised -- all three cases reproduced over a socket on 3.12 and 3.14; the text fix is right, the severity is not Severity was medium when first reported.
