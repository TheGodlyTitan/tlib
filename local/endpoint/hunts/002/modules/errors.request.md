# Module: errors.request

- Stage: verified
- File: endpoint/src/endpoint/errors/request.py

## errors.request-01: The docs say a `RequestValidationError` never leaves the process, but for a wrong `Content-Length` the server has already had the request

- Severity: low
- Type: docs
- Where: `endpoint/src/endpoint/errors/request.py:22-26`, `RequestValidationError`; `endpoint/docs/guides/errors.md:9`
- Files: `endpoint/src/endpoint/errors/request.py`, `endpoint/docs/guides/errors.md`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

The docstring reads: "Raised before any network call, so a request that fails this way never leaves the process and never costs quota." The errors guide says "Before sending".
A `Content-Length` that differs from the body is found while sending: the server gets the request line and headers, and with too large a length the whole body.

- **Actual:** `RequestValidationError` after the server received `POST /x` and `hello`.
- **Expected:** wording that allows for this.
- **Who meets it:** a reader who relies on it to decide that nothing was sent. Wording only: low.

### Evidence

```python
import socket, threading
from endpoint import HTTPXTransport, Request

server = socket.create_server(("127.0.0.1", 0))
got    = []
def read():
    peer, _ = server.accept()
    while data := peer.recv(65536):
        got.append(data)
thread = threading.Thread(target=read, daemon=True)
thread.start()
url       = "http://127.0.0.1:%d/x" % server.getsockname()[1]
transport = HTTPXTransport()
try:
    transport.send(Request("POST", url, headers={"Content-Length": "9"}, content=b"hello"))
except Exception as exc:
    print(type(exc).__name__)
transport.close()
thread.join(2)
received = b"".join(got)
print(received.split(b"\r\n")[0], "body:", received.partition(b"\r\n\r\n")[2])
```

```text
RequestValidationError
b'POST /x HTTP/1.1' body: b'hello'
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0: the same output. With `Content-Length: 3` the server gets the head and no body, blocking and async. With `5,6` or `x` nothing is sent.

### Cause

h11 checks the length as the body is written, after the head. `translate_errors` (`transports/httpx_messages.py:128` and `:159`) turns that into `RequestValidationError`.

### Context

- Known as U-65. From errors.request-01 of hunt 001.
- **Callers:** `endpoint/docs/reference.md:134` says only that arguments do not satisfy the declaration, which is fine.
- **Same fault elsewhere:** `endpoint/docs/operations.md:254` ("At call time, before sending") lists argument faults only, which is right. A later page of a walk can raise it after earlier pages were sent.
- **Must keep working:** The class stays the same; only text changes.
- **Useful:** none

### Fix

Say what is checked first and name the exception.

```python
"""Supplied arguments do not satisfy an operation's declaration.

Arguments are checked before anything is sent. A transport finds a
``Content-Length`` that does not match the body only while sending,
when the server may already have the request, or part of it.
"""
```

- **Tried:** yes, the docstring and the guide row, with ruff, mypy, pyright and lint_docs: no errors.
- **Behavior changes:** none.
- **Trade-offs:** none.
- **Rejected:** sending nothing by checking the length in the engine; it repeats the transport's rule for a header few set by hand.

### Test

No test: wording. In `endpoint/docs/guides/errors.md` the row can read: `The arguments or body are wrong; found before sending, except a Content-Length that does not match the body`.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown.
- With `Content-Length: 0` beside `hello` the server got the whole head, which reads as a complete request, and it was still a `RequestValidationError`. So the docstring now says "the request, or part of it".
- A header with a line break opens a connection and sends nothing, so "before anything is sent" replaces "before any network call".
- Searched `src` and `docs` for the same claim: only this docstring and the guide row make it. Every other `RequestValidationError` is raised before the request is written. The note in Context about a later page of a walk was not run.

## Checked

- Every problem looked at here became a finding or proved wrong.
