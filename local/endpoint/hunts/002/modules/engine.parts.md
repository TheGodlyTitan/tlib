# Module: engine.parts

- Stage: verified
- File: endpoint/src/endpoint/engine/parts.py

## engine.parts-01: Uploading a file opened with an async library fails with a raw `TypeError` halfway through the request

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/parts.py:70-82`, `check_file`
- Files: `endpoint/src/endpoint/engine/parts.py`, `endpoint/tests/test_encoding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A user of `AsyncClient` puts a file whose `read` must be awaited in a multipart body. Endpoint accepts it and starts the request. HTTPX then calls `read` without awaiting it and fails.

- **Actual:** `TypeError: object of type 'coroutine' has no len()`, which `except EndpointError` misses. The server has already received the start of the request.
- **Expected:** A `RequestEncodingError` before anything is sent. `check_file` says it raises "if a file's content is not something that can be uploaded".
- **Who meets it:** An async web service that passes on a Starlette or FastAPI `UploadFile`, or a user of `aiofiles` or `anyio.open_file`. It never works and fails visibly, and `docs/operations.md` promises only "files open in binary mode", so low.

### Evidence

```python
import asyncio, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from starlette.datastructures import UploadFile  # pip install starlette
from endpoint import AsyncClient, EndpointError

started = []

class Server(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_POST(self):
        started.append(1)
        self.rfile.read(int(self.headers.get("Content-Length") or 0))

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()

async def main():
    file = UploadFile(BytesIO(b"DATA"), filename="a.bin")
    async with AsyncClient(f"http://127.0.0.1:{server.server_port}") as api:
        for part in (file, ("a.bin", file), [file]):
            try:
                await api.request("POST", "/up", None, body={"f": part}, media_type="multipart/form-data")
            except Exception as exc:
                await asyncio.sleep(0.1)
                print(type(exc).__name__, "|", exc, "| EndpointError:", isinstance(exc, EndpointError), "| requests:", len(started))

asyncio.run(main())
```

```text
TypeError | object of type 'coroutine' has no len() | EndpointError: False | requests: 1
TypeError | object of type 'coroutine' has no len() | EndpointError: False | requests: 2
TypeError | object of type 'coroutine' has no len() | EndpointError: False | requests: 3
```

Python 3.14.3, httpx2 2.18.1. A small class with `async def read` gives the same on 3.12 and 3.14 with 2.18.1, and on 3.12 with httpx2 2.0.0. `aiofiles`, `anyio.open_file` and `asyncio.StreamReader` were run too, with the same result.

### Cause

- `encode_part` (`endpoint/src/endpoint/engine/parts.py:41`) treats anything with `read` as a file.
- `check_file` (line 77) asks only `hasattr(content, "read")`, not whether `read` can be called without `await`.
- HTTPX's multipart writer is blocking code in both modes (`httpx2/_multipart.py`, `FileField.render_data`), so it gets a coroutine.

### Context

- **Known as U-06.**
- **Callers:** `encode_part`, from `encode_parts` (`endpoint/src/endpoint/engine/bodies.py`), for every multipart body, blocking and async.
- **Same fault elsewhere:** Bare, in a tuple and in a list: all go through `check_file`. A single file body becomes the part `file` and comes here too. Other body forms take no files.
- **Must keep working:** `test_multipart_values_become_fields_and_files`, `test_a_multipart_value_that_cannot_be_sent_is_refused`, and files with a normal `read`.
- **Useful:** `inspect.iscoroutinefunction` answers True for the `read` of all five kinds tried.

### Fix

Refuse it where a text file is already refused, after `content` is taken out of the tuple. Add it to the `Raises` text of `encode_part`.

```python
from inspect import iscoroutinefunction

    if iscoroutinefunction(getattr(content, "read", None)):
        raise RequestEncodingError(
            f"multipart file {name!r} is read with `await`, which an upload "
            f"cannot do; read it first and pass its bytes",
        )
```

- **Tried:** Yes: every kind above raises `RequestEncodingError` and no request starts. The full suite passes on 3.12 and 3.14 with this, this area's other fixes and messages.options-01 applied together; ruff, mypy and pyright are clean.
- **Still accepted:** `BytesIO`, named and spooled temporary files, an unbuffered file, a `zipfile` member, `GzipFile`, a wrapper using `__getattr__`, a `read` made with `functools.partial`, and all kinds of bytes: each bare, in a tuple and in a list.
- **Behavior changes:** `RequestEncodingError` in place of `TypeError`, raised before sending. `AsyncMockTransport`, which never reads the file, now refuses it too.
- **Trade-offs:** A user's own transport that awaits such a file would stop working; none is known. An object whose plain `read` returns an awaitable is not recognised and fails as today.
- **Rejected:** Reading the file for the caller: `encode_body` is shared by both modes and cannot await.

### Test

In `endpoint/tests/test_encoding.py`, add an object with `async def read`, bare, in a tuple and in a list, beside `test_a_multipart_value_that_cannot_be_sent_is_refused`. Assert `RequestEncodingError` naming `await`. Run: it fails today and passes with the fix.

### Verified

Reproduced with Starlette's `UploadFile` on 3.14. A class with `async def read` is accepted today on 3.12 and 3.14, bare, in a tuple and in a list, and refused with the fix. No file type that works today is refused. Severity kept: it never works, and fails visibly.

## Checked

- Every problem looked at here became a finding or proved wrong.
