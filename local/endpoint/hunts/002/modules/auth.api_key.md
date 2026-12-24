# Module: auth.api_key

- Stage: verified
- File: endpoint/src/endpoint/auth/api_key.py

## auth.api_key-01: An API key named by an enum member is sent under the wrong query name

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/auth/api_key.py:64`, `ApiKeyAuth.apply`
- Files: `endpoint/src/endpoint/auth/api_key.py`, `endpoint/tests/test_core.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

An SDK keeps its parameter names in a `class Name(str, Enum)` and passes one to `ApiKeyAuth` for a query key. The key is sent as `Name.KEY=k`, so the API sees no key.

- **Actual:** `?Name.KEY=k`.
- **Expected:** `?api_key=k`, which `params=` on the client sends for the same member, and which `ApiKeyAuth` itself sends when the key goes in a header.
- **Who meets it:** An SDK author using a `str` enum, which the `name: str` annotation allows. No example does it. The API refuses the call at once, so it fails visibly: low. A `StrEnum` is not affected.

### Evidence

```python
from enum import Enum
import httpx2
from endpoint import ApiKeyAuth, Client, HTTPXTransport

class Name(str, Enum):
    KEY = "api_key"

def server(request):
    print("  sent", request.url.query.decode(), request.headers.get("api_key"))
    return httpx2.Response(200, json={})

for label, options in (
    ("auth, query",  {"auth": ApiKeyAuth("k", Name.KEY, "query")}),
    ("auth, header", {"auth": ApiKeyAuth("k", Name.KEY)}),
    ("params=",      {"params": {Name.KEY: "k"}}),
):
    print(label)
    wire = HTTPXTransport(transport=httpx2.MockTransport(server))
    Client("https://a.test", transport=wire, **options).request("GET", "/x", dict)
```

```text
auth, query
  sent Name.KEY=k None
auth, header
  sent  k
params=
  sent api_key=k None
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

### Cause

`apply` puts `self.name` in `Request.params` unchanged (`endpoint/src/endpoint/auth/api_key.py:64`). `complete_url` (`endpoint/src/endpoint/transports/httpx_messages.py:162`) gives the pairs to `urlencode`, which writes `str(name)`: `Name.KEY`. A header works because HTTPX encodes the `str` value itself.

### Context

- **Known as U-36**, retested.
- **Callers:** `follow_hops` (`endpoint/src/endpoint/engine/hops.py`) and `exchange` (`endpoint/src/endpoint/engine/exchange.py`) call `apply`; `endpoint/examples/fred/client.py:146` uses a query key, named by plain text.
- **Same fault elsewhere:** none. `encode_params`, `encode_query` and per-call options already use `name_text`. Blocking and async share `apply`.
- **Must keep working:** a key replaces a parameter of the same name, and a URL that already names it keeps its own (`endpoint/tests/test_core.py:634`, `endpoint/tests/test_execution.py:1753`).
- **Useful:** `name_text` (`endpoint/src/endpoint/messages/query.py:226`) is exported from `endpoint.messages`, which sits below `auth` in `endpoint/tests/test_layers.py`.

### Fix

Turn the name into text once, when the object is made, so both comparisons in `apply` use it too.

```python
from endpoint.messages import name_text

# last in __post_init__
# `urlencode` would write an enum member as ``Class.MEMBER``.
object.__setattr__(self, "name", name_text(self.name))
```

- **Tried:** yes; the script then prints `api_key=k`. Run with every other code fix of these nine reports, engine.hops-02, messages.options-02 and engine.exchange-01 (a) in one scratch copy: the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and on 3.12 with httpx2 2.0.0, once `test_a_broken_exchange_is_a_transport_error` is changed as transports.httpx_messages-01 says. Ruff, mypy and pyright are clean.
- **Behavior changes:** `ApiKeyAuth(...).name` and its `repr` hold plain text where a member was given.
- **Trade-offs:** none
- **Rejected:** converting in `complete_url`: every other name is already text there.

### Test

In `endpoint/tests/test_core.py`, beside the query-key test at line 634: `ApiKeyAuth("k", Name.KEY, "query").apply(request).params == (("api_key", "k"),)`, compared through `urlencode` or by `type(name) is str`, since a `str` member equals its value and would pass today.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0, before and after the fix: as stated.
- Low is right: a `str` enum for this name is unusual, and an API that needs the key refuses the call.

## Checked

- Every problem looked at here became a finding or proved wrong.
