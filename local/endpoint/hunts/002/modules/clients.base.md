# Module: clients.base

- Stage: verified
- File: endpoint/src/endpoint/clients/base.py

## clients.base-01: An AsyncClient used in a second `asyncio.run` fails, and no guide says so

- Severity: low
- Type: docs
- Where: `endpoint/docs/execution.md:141-149`, "Event loops"; `endpoint/src/endpoint/clients/async_client.py:29`, `AsyncClient`
- Files: `endpoint/docs/execution.md`, `endpoint/src/endpoint/clients/async_client.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A script makes one `AsyncClient` and calls `asyncio.run` twice with it. The second run fails with a bare `RuntimeError` that `except EndpointError` does not catch, and nothing in the docs warns of it.

- **Actual:** `RuntimeError: Event loop is closed` in run 2. Run 3 works again.
- **Expected:** The guide on event loops says that a client belongs to one loop. Today it says only that `AsyncClient` "never creates, closes or otherwise touches an event loop".
- **Who meets it:** Someone with a client at module level in a script, who runs two calls apart. It fails visibly, and the fix is wording: low.

### Evidence

```python
import asyncio, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import AsyncClient, EndpointError

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *args): pass
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
host = f"http://127.0.0.1:{server.server_port}"

api = AsyncClient(host)
for run in (1, 2, 3):
    try:
        print("one client, run", run, asyncio.run(api.request("GET", "/x", dict)))
    except Exception as error:
        print("one client, run", run, type(error).__name__, error, "| EndpointError:", isinstance(error, EndpointError))

async def fresh():
    async with AsyncClient(host) as api:
        return await api.request("GET", "/x", dict)

for run in (1, 2):
    print("new client, run", run, asyncio.run(fresh()))
```

```text
one client, run 1 {}
one client, run 2 RuntimeError Event loop is closed | EndpointError: False
one client, run 3 {}
new client, run 1 {}
new client, run 2 {}
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

### Cause

The HTTPX connection pool keeps the connection opened in the first loop, which `asyncio.run` closed. Endpoint's renewal lock, an `asyncio.Lock` made at `endpoint/src/endpoint/clients/base.py:217`, is bound to a loop once a call has to wait for it. An `auth` with `refresh` then fails in a second run even on a mock transport, when two calls are refused together: `RuntimeError: <asyncio.locks.Lock ...> is bound to a different event loop`.

### Context

- **Known as U-07.** Both cases were run again.
- **Callers:** none depend on it.
- **Same fault elsewhere:** none. A blocking client has no loop.
- **Must keep working:** nothing near it changes.
- **Useful:** the last two lines of the output show that a new client in each run works.

### Fix

Add to "Event loops" in `endpoint/docs/execution.md`, and the first sentence to the docstring of `AsyncClient`.

```text
Use an `AsyncClient` in one event loop only. Its open connections and its
renewal lock belong to the loop that first used them, so a second
`asyncio.run` with the same client can raise `RuntimeError`. Make the client
inside the function you give to `asyncio.run`.
```

- **Tried:** the advice, yes: see the two "new client" lines. The wording, no.
- **Behavior changes:** none
- **Trade-offs:** the bare `RuntimeError` stays.
- **Rejected:** turning the `RuntimeError` into an Endpoint error: it can only be known by its text. A new connection pool for each loop: the first one could no longer be closed properly.

### Test

None for the wording.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown. Ran the renewal lock on both Pythons, two refused calls in each of two runs: the second run fails as quoted in Cause.
- Worth fixing although only wording: the error is a bare `RuntimeError` that does not name the mistake, and the guide on event loops reads as if none mattered.

## clients.base-02: `url_for` does not say that it raises for a malformed path or a closed client

- Severity: low
- Type: docs
- Where: `endpoint/src/endpoint/clients/base.py:335-338`, `BaseClient.url_for`; `endpoint/src/endpoint/components/base.py:234-238`, `BaseComponent.url_for`
- Files: `endpoint/src/endpoint/clients/base.py`, `endpoint/src/endpoint/components/base.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

The docstrings of both `url_for` methods list only `RequestValidationError`. A path with a broken placeholder raises `DefinitionError`, and a closed client or an unmounted component raises `ConfigurationError`.

- **Actual:** three error types, one documented.
- **Expected:** `Raises` names each error a caller has to expect, as `fill_address` does for the same `DefinitionError`.
- **Who meets it:** A caller of the public `url_for` who catches what the docstring names. Wording only: low.

### Evidence

```python
from endpoint import Client, Resource, mount

class Books(Resource[dict]):
    PATH = "/books"

class Api(Client):
    HOST = "https://a.test"
    @mount()
    def books(self) -> Books: ...

api = Api()
def show(owner, path, values={}):
    try: print(type(owner).__name__, path, owner.url_for(path, values))
    except Exception as error: print(type(owner).__name__, path, type(error).__name__, error)

books = api.books
for owner in (api, books):
    show(owner, "/x/{")
    show(owner, "/{a}/{a}", {"a": 1})
    show(owner, "/{id}")
api.close()
show(api, "/x")
show(Books(), "/x")
```

```text
Api /x/{ DefinitionError path '/x/{' contains a malformed placeholder; each brace must belong to one {identifier}
Api /{a}/{a} DefinitionError path '/{a}/{a}' repeats the placeholder(s) a; each may appear once
Api /{id} RequestValidationError path '/{id}' is missing a value for id
Books /x/{ DefinitionError path '/x/{' contains a malformed placeholder; each brace must belong to one {identifier}
Books /{a}/{a} DefinitionError path '/{a}/{a}' repeats the placeholder(s) a; each may appear once
Books /{id} RequestValidationError path '/books/{id}' is missing a value for id
Api /x ConfigurationError Api is closed; build a new client rather than reusing a closed one
Books /x ConfigurationError Books is not mounted on a client; declare it with @mount rather than constructing it directly
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

### Cause

`fill_address` (`endpoint/src/endpoint/messages/addresses.py:31`) parses the path and raises `DefinitionError`, and `require_runtime` raises `ConfigurationError`. Neither was carried into the `Raises` sections above it.

### Context

- **Known as U-22**, which named `DefinitionError` only.
- **Callers:** `_direct_call` in both classes, whose errors reach the caller of `request`. `request` has no `Raises` section, so it states nothing wrong.
- **Same fault elsewhere:** the component's docstring also leaves out the missing value, which the client's names.
- **Must keep working:** nothing changes at runtime.
- **Useful:** `require_runtime` and `fill_address` document the same errors; copy their wording.

### Fix

```text
# BaseClient.url_for
`DefinitionError`
    If `path` holds a malformed or repeated placeholder.
`RequestValidationError`
    If `values` names no placeholder, or one has no value.
`ConfigurationError`
    If the client has been closed.

# BaseComponent.url_for
`DefinitionError`
    If `path` holds a malformed or repeated placeholder.
`RequestValidationError`
    If `values` contradicts one a mount fixed or names no
    placeholder, or one has no value.
`ConfigurationError`
    If the component is not mounted on a client.
```

- **Tried:** no; wording only.
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** none

### Test

None for the wording.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown.
- Worth fixing although only wording: `url_for` is public, and its `Raises` is the only place that names its errors. The change is a few lines and carries no risk.

## Checked

- The `trail check` conflict at `endpoint/src/endpoint/clients/base.py:161`, against learning l-a07d795d ("Merge helpers as client methods" is ruled out): a false alarm. **Recommended: change neither the line nor the learning.**
  - The line is `check_methods("retry=", retry, "next_delay", "should_retry_error")`. It checks a retry policy, and merges nothing.
  - The learning is still followed: `inherited_maps`, `merge_declared` and `check_bound` are functions below the class, with the reason in a comment above them.
  - `trail check` no longer reports it. At commit 6d97b68 it gives "no conflicts" against `main` and against `origin/main`, and `clients/base.py` has not changed since `d18b7cb`, so only what `trail` compares changed. Why was not looked into. Run again while verifying: "no conflicts".
  - If it comes back, replace the learning with one that names the functions: "`merge_declared` and `inherited_maps` as methods of `BaseClient`".
