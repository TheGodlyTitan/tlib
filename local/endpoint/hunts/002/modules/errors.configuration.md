# Module: errors.configuration

- Stage: verified
- File: endpoint/src/endpoint/errors/configuration.py

## errors.configuration-01: The `ConfigurationError` description leaves out an adapter that has no `convert()`

- Severity: low
- Type: docs
- Where: `endpoint/src/endpoint/errors/configuration.py:24-29`, `ConfigurationError`
- Files: `endpoint/src/endpoint/errors/configuration.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

The docstring reads: "Raised for a missing host, a setting of the wrong kind, a transport mismatched to the execution mode, or use of a client that has already been closed."
An `ADAPTER` without `convert()` raises it too, on the first body that is not JSON.

- **Actual:** that cause is not listed.
- **Expected:** the list names it.
- **Who meets it:** someone writing their own adapter who reads what the error covers. Wording only: low.

### Evidence

```python
import asyncio
from endpoint import Client, AsyncClient, ConfigurationError, Response
from endpoint.testing import MockTransport, AsyncMockTransport

class Decodes:
    def decode(self, content, target): return content
    def encode(self, value): return b""

class Api(Client):
    ADAPTER = Decodes
class AApi(AsyncClient):
    ADAPTER = Decodes

reply = lambda r: Response(200, {"content-type": "text/csv"}, b"a\n1\n")
try:
    Api(host="https://h.test", transport=MockTransport(fallback=reply)).request("GET", "/x", list[dict])
except ConfigurationError as e:
    print(e)
try:
    asyncio.run(AApi(host="https://h.test", transport=AsyncMockTransport(fallback=reply)).request("GET", "/x", list[dict]))
except ConfigurationError as e:
    print("async:", e)
```

```text
Decodes has no convert(), so it cannot build a model from a text/csv body
async: Decodes has no convert(), so it cannot build a model from a text/csv body
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1 and 2.0.0: the same output.

### Cause

Raised at `endpoint/src/endpoint/engine/responses.py:150-154` and `endpoint/src/endpoint/adapters/registry.py:108-114`.

### Context

- Known as U-69.
- **Callers:** `endpoint/docs/reference.md:118` and `docs/guides/errors.md:8` give the general sentence only, which is right.
- **Same fault elsewhere:** The other causes found by search (empty credentials, a missing extra, a mock with no route) are each a setting or set-up fault.
- **Must keep working:** none
- **Useful:** The `extending.md` table already marks `convert` as needed "for non-JSON".

### Fix

Add the cause to the sentence.

```python
"""A client is configured in a way that cannot serve a request.

Raised for a missing host, a setting of the wrong kind, a transport
mismatched to the execution mode, an adapter with no ``convert()`` for
a body that is not JSON, or use of a client that has already been
closed.
"""
```

- **Tried:** the docstring, with ruff and lint_docs: no errors.
- **Behavior changes:** none.
- **Trade-offs:** none.
- **Rejected:** listing every raise site; the list would drift again.

### Test

No test: wording.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown. Read both raise sites (`engine/responses.py:151`, `adapters/registry.py:110`): both are for a body that is not JSON.
- **Wording corrected** from "an ``ADAPTER``" to "an adapter": `adapter=` and a registered adapter reach the same check.
- Ruff and lint_docs on the new docstring: clean.

## Checked

- Every problem looked at here became a finding or proved wrong.
