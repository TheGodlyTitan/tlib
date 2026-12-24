# Module: components.base

- Stage: verified
- File: endpoint/src/endpoint/components/base.py

## components.base-01: A component's `HOST` that a client would refuse is accepted, and fails only when called

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/components/base.py:92`, `BaseComponent.__init_subclass__`
- Files: `endpoint/src/endpoint/components/base.py`, `endpoint/src/endpoint/messages/addresses.py`, `endpoint/src/endpoint/messages/__init__.py`, `endpoint/src/endpoint/clients/checks.py`, `endpoint/tests/test_binding.py`
- Depends: none
- After: none
- Question: Today a component's `HOST` needs only an `http` or `https` scheme with `//`, and no `?` or `#`, and its docstring says less is checked than for a client's. Check it as a client's host is checked (a), or keep the lighter check (b)? (a) refuses, when the class is defined, some hosts that deliver requests today: a port above 65535, which wraps round to another port; a port written with a space, `+`, `_` or non-ASCII digits; and a space at the end of a path, sent as `%20`. The other hosts it refuses fail on every call with the built-in transport. IPv6 addresses, user names and passwords, `{region}` in a host name or path and spaces inside a path stay accepted; `:{port}` is refused, and fails today with that transport. Recommended: (a). The client refuses the same forms already, and none of them is written on purpose.
- Note: none
- Verdict: confirmed

### Problem

A `HOST` with a bad port, a space or no host name defines cleanly. Each call then fails with a transport or request error that reads like a network fault. A trailing space after a path is sent as `%20`, and port `N+65536` reaches port `N`.

- **Actual:** accepted; `TransportError` or `RequestValidationError` on each call.
- **Expected:** `ConfigurationError` when the class is defined, as `Client(host=...)` gives.
- **Who meets it:** a typo in `HOST`. It mostly fails visibly: low.
- **Why it is worth fixing:** the fix moves an existing condition to where both can ask it, and a wrapped port sends the credential to a port nobody wrote.

### Evidence

```python
from endpoint import Client, ConfigurationError, EndpointError, Resource, mount, operation

for host in ("https://a.test:abc", "https://a b.test", "https://", "https://a.test/v1 "):
    try:
        Client(host=host, timeout=2)
        print("client accepted", repr(host))
    except ConfigurationError:
        print("client refused ", repr(host))

    class R(Resource):
        HOST = host

        @operation.get("/x")
        def get(self) -> dict: ...

    class Api(Client):
        HOST = "https://api.test"

        @mount()
        def r(self) -> R: ...

    with Api(timeout=2) as api:
        try:
            print("   component sends", repr(api.r.url_for("/x", {})))
            api.r.get()
        except EndpointError as exc:
            print("   then", type(exc).__name__)
```

```text
client refused  'https://a.test:abc'
   component sends 'https://a.test:abc/x'
   then RequestValidationError
client refused  'https://a b.test'
   component sends 'https://a b.test/x'
   then TransportError
client refused  'https://'
   component sends 'https:/x'
   then TransportError
client refused  'https://a.test/v1 '
   component sends 'https://a.test/v1 /x'
   then TransportError
```

Python 3.12.10 and 3.14.3 (httpx2 2.18.1) print the same. Against a local server, httpx2 2.18.1 and 2.0.0 alike: `HOST = "http://127.0.0.1:{port+65536}"` delivered `/x` with `Authorization: Bearer KEY` to `port`, and `".../v1 "` delivered `/v1%20/x`.

### Cause

`__init_subclass__` asks only `is_complete`, `?` and `#` (`components/base.py:92-99`). The full test is in `check_host` (`clients/checks.py`), which `components` may not import: both are in one layer (`tests/test_layers.py`).

### Context

- **Known as U-23.** Retested.
- **Callers:** `declared_host` puts the value before every path and into `_direct_call`'s runtime.
- **Same fault elsewhere:** the client is right. messages.origins-01 adds a password check to both places.
- **Order:** neither needs the other. Where both are in, `has_late_password` must stay first in `check_host` and in `__init_subclass__`, so that no later message quotes such a host. clients.base-02 changes the docstring of `url_for` in the same file and does not overlap.
- **Must keep working:** `test_a_components_host_that_works_stays_accepted`, including `https://{region}.files.test`, which the client's test also accepts.
- **Useful:** `check_host`'s own condition.

### Fix

Move that condition to `messages` as `is_sendable(host)`, beside `is_complete`, and ask it from both.

```python
# messages/addresses.py
def is_sendable(host: str) -> bool:
    try:
        split = urlsplit(host)
        split.port  # Raises where it is not a number up to 65535.
    except ValueError:
        return False
    # `urlsplit` drops a tab or a newline, so the text is read as given.
    unsendable = host != host.strip() or any(
        char.isascii() and not char.isprintable() for char in host
    )
    name = split.hostname or ""
    return not unsendable and is_complete(host) and bool(name) and " " not in name

# `urlsplit` is imported there from urllib.parse; export is_sendable in messages
# clients/checks.py:   if not is_sendable(host): raise ...
# components/base.py:  not is_sendable(host) or "?" in host or "#" in host
```

Change the last sentences of the class's `Raises` to match.

- **Tried:** yes, alone and with messages.origins-01 and clients.base-02. All four hosts are refused at definition. Suite 3023 and 3031 passed; ruff, mypy, pyright clean.
- **Behavior changes:** those hosts raise `ConfigurationError` when the class is defined.
- **Trade-offs:** a component with any of the forms the question lists as working today stops importing.
- **Rejected:** importing `check_host` from `clients`: breaks the layer rule.

### Test

Add `https://`, `https://files.test:abc`, `https://files.test:99999`, `https://a b.test` and `https://files.test ` to `test_a_components_host_is_checked` in `endpoint/tests/test_binding.py`.

### Verified

- Reproduced on 3.12 and 3.14.
- Ran 44 hosts through the component and the client, before and after, on both: the component now refuses exactly what the client refuses among them, and nothing else changes. Against a local server, on the unchanged code, a port plus 65536, `: port`, `:+port`, a `_` in the port and `/v1 ` each delivered a request.
- The fix passes the suite without messages.origins-01, so **Depends** is now `none`: an owner's "no" there must not skip this one.
- Applied with messages.origins-01 and clients.base-02 in the same copy as the other findings: suite, ruff, mypy, pyright on both Pythons and the docstring check clean, and three hosts holding `SEC` are refused without printing it.

## Checked

- Every problem looked at here became a finding or proved wrong.
