# Module: engine.requests

- Stage: verified
- File: endpoint/src/endpoint/engine/requests.py

## engine.requests-01: Setting `Content-Type` on an upload makes the API receive no files

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/engine/requests.py:93-105`, `build_call`
- Files: `endpoint/src/endpoint/engine/requests.py`, `endpoint/docs/operations.md`, `endpoint/tests/test_encoding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A user uploads a file and also writes `Content-Type: multipart/form-data` by hand, as a header of the call, the operation or the options. The header goes out without the boundary that separates the parts. The API cannot find any part in the body.

- **Actual:** The body is sent, and the server reads no parts. Endpoint reports nothing.
- **Expected:** The parts arrive. The comment at line 95 says "The transport writes it, with the boundary the body needs".
- **Who meets it:** Anyone copying a header from an API's reference, which often shows `Content-Type: multipart/form-data`. Such a reference is all it takes, and an API that does not insist on the file accepts the call and loses it silently, so medium.

### Evidence

```python
import asyncio, email, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import AsyncClient, Client

class Echo(BaseHTTPRequestHandler):  # answers with the names of the parts it can read
    def log_message(self, *args): pass
    def do_POST(self):
        label = self.headers["Content-Type"]
        body  = self.rfile.read(int(self.headers["Content-Length"]))
        whole = email.message_from_bytes(f"Content-Type: {label}\r\n\r\n".encode() + body)
        parts = whole.get_payload() if whole.is_multipart() else []
        found = [part.get_param("name", header="content-disposition") for part in parts]
        reply = f"parts read: {found}".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

server = ThreadingHTTPServer(("127.0.0.1", 0), Echo)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = f"http://127.0.0.1:{server.server_port}"
FORM = "multipart/form-data"

def ask(api, headers):
    return api.request("POST", "/up", str, body={"scan": b"DATA"}, media_type=FORM, headers=headers)

async def ask_async(headers):
    async with AsyncClient(HOST) as api: return await ask(api, headers)

for headers in ({}, {"Content-Type": FORM}, {"Content-Type": "application/json"},
                {"Content-Type": f"{FORM}; boundary=abc"}):
    print(headers, "->", ask(Client(HOST), headers), "| async", asyncio.run(ask_async(headers)))
```

```text
{} -> parts read: ['scan'] | async parts read: ['scan']
{'Content-Type': 'multipart/form-data'} -> parts read: [] | async parts read: []
{'Content-Type': 'application/json'} -> parts read: [] | async parts read: []
{'Content-Type': 'multipart/form-data; boundary=abc'} -> parts read: ['scan'] | async parts read: ['scan']
```

The same on 3.12 and 3.14 with httpx2 2.18.1, and on 3.12 with 2.0.0.

### Cause

- Line 96 sets `Content-Type` to `None`, which removes a client default.
- `headers` (line 104) and `options.headers` (line 105) are merged afterwards and put a label back.
- `send_kwargs` hands it to HTTPX, which keeps a given `Content-Type`. It reads a boundary from it only if it starts with `multipart/form-data` and names one (`httpx2/_multipart.py`, `get_multipart_boundary_from_content_type`), else it writes a random one that no header names.

### Context

- **Known as U-11.**
- **Callers:** `build_call` builds every call. An operation's `headers=`, a `Header` marker, `headers=` on `request` and `RequestOptions(headers=)` were all run and all fail.
- **Same fault elsewhere:** Not a client's `HEADERS`, which is already dropped (run). Not other body forms, whose label needs nothing from the body.
- **Must keep working:** A caller's own `multipart/form-data; boundary=...`, which works today. For other bodies a caller's label still wins, as the table in `docs/architecture.md` says.
- **Not affected:** `bytes` sent as `multipart/related` or `multipart/mixed` with the caller's boundary, a JSON body with its own label, and a call with no body. All were run and keep their label.
- **Useful:** messages.options-01 changes the idempotency key a few lines below, in the same file. Both were applied together, and either can go first. engine.hops-01 removes `Content-` headers where a redirect drops the body, so nothing here comes back on that `GET`.

### Fix

After the headers are merged, drop a label the body cannot be read with, so that the transport writes its own. Say in the multipart paragraph of `docs/operations.md` that the `Content-Type` is written for you.

```python
    merged = merge_headers(merged, options.headers)
    if files and not names_boundary(merged):
        # Without the boundary the API could not take the body apart.
        merged = merge_headers(merged, {"Content-Type": None})


def names_boundary(headers: Mapping[str, str]) -> bool:
    """Return whether a ``Content-Type`` names the boundary to write with."""
    label = Headers(headers).get("Content-Type", "")
    # Compared as HTTPX does, which else writes a boundary of its own.
    return (
        label.startswith("multipart/form-data") and "boundary=" in label.lower()
    )
```

- **Tried:** Yes: all four lines print `['scan']`, also for the operation, marker and options forms, and on httpx2 2.0.0. The full suite passes on 3.12 and 3.14 with this, this area's other fixes and messages.options-01 applied together; ruff, mypy and pyright are clean.
- **Behavior changes:** A label without a usable boundary is replaced on multipart calls, `application/json` and `multipart/mixed` included; none of those can be read today. An empty multipart body (`{}`) sends no parts and keeps the caller's label, as today.
- **Trade-offs:** A caller's wrong label is corrected without a word. `Request.headers` and a mock no longer show it. A user's own transport that writes `multipart/mixed` from that label would lose it; none is known.
- **Rejected:** Raising an error: the intent is clear, and the most common form is right except for the boundary. Not merging the caller's label at all: that breaks a caller's own boundary.

### Test

In `endpoint/tests/test_encoding.py`, with a mock: a multipart body sent with `multipart/form-data`, `application/json` or `multipart/mixed; boundary=a` has no `Content-Type` header, and one with `multipart/form-data; boundary=a` keeps it. So does a `bytes` body with `multipart/related; boundary=a`. Run: the first three fail today, and all pass with the fix.

### Verified

Reproduced on 3.12 and 3.14, and on 3.12 with httpx2 2.0.0, blocking and async; the fix gives `['scan']` on every line. HTTPX's own boundary rule was read in both releases and matches `names_boundary` for every label tried, `Boundary="a"` and `Multipart/Form-Data` included. Changed `files is not None` to `files`, so that an empty body is left alone.

## Checked

- Every problem looked at here became a finding or proved wrong.
