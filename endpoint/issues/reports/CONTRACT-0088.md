---
id: CONTRACT-0088
title: "No client hook reports a request that got no response, such as a timeout"
type: contract
severity: low
status: fixed
where: "src/endpoint/engine/observers.py:19"
symbol: "ResponseObserver"
files:
  - "src/endpoint/engine/observers.py"
  - "src/endpoint/engine/hops.py"
  - "src/endpoint/clients/base.py"
  - "tests/test_hooks.py"
depends: []
after: []
known_as:
  - "submission/refactor-review-01/B10b"
question: ""
answer: ""
note: "Found by the adoption review `local/endpoint/adoptions/01-corvid-freight.md`, Improvement 2, and listed as B10 of the refactoring review of 2026-12-25. Fixed in b7a9598, not yet checked independently."
commits:
  - "b7a95982bbb430de350f84ea71cc1107ea9d7bf3"
duplicate_of: ""
---

## Problem

A client counts its requests and failures with `on_request` and `on_response`.

- **Actual:** when the transport fails, `on_request` runs and `on_response` does not. No other hook reports the failure.
- **Expected:** a hook that is told of every attempt, failed ones included.
- **Who meets it:** a service that measures error rates and timeouts for each API.

## Evidence

```python
import inspect

from endpoint import Client, EndpointTimeoutError
from endpoint.testing import MockTransport


def fail(request):
    raise EndpointTimeoutError("too slow")


seen = []
options = {
    "on_request": lambda request: seen.append("on_request"),
    "on_response": lambda response: seen.append("on_response"),
}
if "on_attempt" in inspect.signature(Client.__init__).parameters:
    options["on_attempt"] = lambda event: seen.append("on_attempt")
client = Client("https://h.test", transport=MockTransport(fallback=fail), retry=None, **options)
try:
    client.request("GET", "/x", dict)
except Exception as exc:
    print(type(exc).__name__, seen)
```

```text
EndpointTimeoutError ['on_request']
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414, and Python 3.12. Run at a4103ac. At b7a9598, which has the fix, it prints:

```text
EndpointTimeoutError ['on_request', 'on_attempt']
```

## Cause

`on_response` takes a response, and there is none to give it. The engine raised the transport's error again without calling a hook.

## Context

- **Line:** `where` is the line at a4103ac
- **Must keep working:** `on_response` runs only with a response

## Fix

Add a hook for every attempt. b7a9598 adds `on_attempt=`, called with an `AttemptEvent`.

- **Tried:** yes, in b7a9598, with the output above

## Test

`tests/test_hooks.py`, added by b7a9598.

## Verified

2026-12-26: the claim was read and accepted; see the next line.

2026-12-26: already in main at this commit. Undoing the change makes test_hooks.py fail. Checked by the session that made the change, not by a separate checker.
