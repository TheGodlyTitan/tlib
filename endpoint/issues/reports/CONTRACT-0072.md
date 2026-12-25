---
id: CONTRACT-0072
title: "A redirect to an address that is not valid is reported as a mistake in the caller's request"
type: contract
severity: low
status: fixed
where: "src/endpoint/engine/hops.py:152"
symbol: "redirect_request"
files:
  - "src/endpoint/engine/hops.py"
  - "tests/test_execution.py"
depends: []
after:
  - "BUG-0146"
known_as:
  - "HUNT-002/engine.hops-03"
question: ""
answer: ""
note: ""
commits:
  - "570d3e9096850962407838a2b30ef6ba7acc2406"
duplicate_of: ""
---

## Problem

With `MAX_REDIRECTS` set, a broken server redirects to an IP address that cannot exist.

- **Actual:** `RequestValidationError: ... is not sendable`, though the caller sent nothing wrong.
- **Expected:** `HTTPStatusError` for the 302, as a bad port gives: "An address that does not parse ... is not followed", says the docstring of `redirect_request`.
- **Who meets it:** only a client that follows redirects, against a server with a broken `Location`. It fails visibly.

## Evidence

```python
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import Client

PLACES = {
    "/port": "https://h.test:abc/x",
    "/ipv4": "https://1.2.3.999/x",
    "/ipv6": "https://[v1.a]/x",
}

class Server(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", PLACES[self.path])
        self.send_header("Content-Length", "0")
        self.end_headers()

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = f"http://127.0.0.1:{server.server_port}"

class Api(Client): MAX_REDIRECTS = 2

for path in PLACES:
    try: Api(HOST).request("GET", path, str)
    except Exception as exc: print(type(exc).__name__, "|", str(exc).replace(HOST, "HOST"))
```

```text
HTTPStatusError | GET HOST/port returned 302
RequestValidationError | GET https://1.2.3.999/x is not sendable: Invalid IPv4 address: '1.2.3.999'
RequestValidationError | GET https://[v1.a]/x is not sendable: Invalid IPv6 address: '[v1.a]'
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. With httpx2 2.0.0 all three lines are a `TransportError`, because that version reads the `Location` itself. The fix changes nothing there.

## Cause

`redirect_request` checks the port, and `urlsplit` accepts both of these hosts. HTTPX refuses them later, when the next request is built, where the error means a bad request.

## Context

- **Callers:** `engine/hops.py:123`, `follow_hops`
- **Same fault elsewhere:** engine.hops-02 is about an address `same_origin` cannot read; its fix does not reach these. An international name that is not valid (`https://é..x/`) and an address over 65,536 characters give the same wrong error, and this fix does not reach them: only HTTPX can tell.
- **Must keep working:** `https://[::1]/` and `https://1.2.3.4/` are still followed
- **Useful:** none

Legacy HUNT-002/engine.hops-03 · local/endpoint/hunts/002/findings.md:112 · local/endpoint/hunts/002/modules/engine.hops.md:232

`endpoint/src/endpoint/engine/hops.py:152`, `redirect_request`

Baseline 6d97b68b0d02. Recorded outcome open.

## Fix

Read the host in the same `try` that reads the port. `AddressValueError` is a `ValueError`, which it already catches.

```python
        name = urlsplit(url).hostname or ""
        if host.startswith("["):
            IPv6Address(name)
        elif DOTTED.fullmatch(name):  # re.compile(r"[0-9]+(?:\.[0-9]+){3}")
            IPv4Address(name)
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** the rarer addresses under Context stay as they are
- **Rejected:** none

## Test

In `endpoint/tests/test_execution.py`, beside the test of a bad port: both addresses give `HTTPStatusError`, and a redirect to a valid IPv6 address is followed.

## Verified

- Ran the script on 3.14.3 and 3.12.10: the output is as shown. With httpx2 2.0.0 all three are `TransportError`, with and without the fix.
- Gave 26 addresses to `redirect_request`. The fix stops the wrong IP addresses, one with a port or a user name included, and `[::1]`, `1.2.3.4`, `[fe80::1%eth0]` and `1.2.3` are still followed. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: named the addresses the fix does not reach, and the pattern takes ASCII digits only, as HTTPX's does.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. A redirect to an IP address that cannot exist is not followed, and raises HTTPStatusError. Integrated baseline at 23987ad0d6e5d9353b1373006a40513c0f72a40e: 3954 passed, 22 skipped on 3.12.10; 3975 passed, 1 skipped on 3.14.3; ruff, mypy, pyright and docstrings clean.
