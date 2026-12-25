# Module: transports.checks

- Stage: verified
- File: endpoint/src/endpoint/transports/checks.py

## transports.checks-01: A transport class with a decorated `send` is accepted, and the first call fails with a raw `TypeError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/checks.py:31-56`, `refuse_bare_class`
- Files: `endpoint/src/endpoint/transports/checks.py`, `endpoint/tests/test_transports.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A custom transport has a logging or timing decorator on `send`. Passing the class and forgetting the parentheses is then not noticed when the client is made. The first call fails with an error that does not name the mistake.

- **Actual:** `TypeError: Mine.send() missing 1 required positional argument: 'request'`, which `except EndpointError` misses.
- **Expected:** `ConfigurationError: Mine is a class; pass an instance of it`, as for `HTTPXTransport` and as the docstring of `require_sync` says: "Also for a class passed in place of an instance."
- **Who meets it:** The author of a custom transport with a `*args, **kwargs` decorator who leaves out the parentheses. Unusual, and it fails visibly on the first call: low.

### Evidence

```python
import asyncio, functools
from endpoint import AsyncClient, Client, EndpointError, Response

def logged(send):
    @functools.wraps(send)
    def inner(*args, **kwargs): return send(*args, **kwargs)
    return inner

def logged_async(send):
    @functools.wraps(send)
    async def inner(*args, **kwargs): return await send(*args, **kwargs)
    return inner

class Mine:
    @logged
    def send(self, request): return Response(200)
    def close(self): pass

class AsyncMine:
    @logged_async
    async def send(self, request): return Response(200)
    async def close(self): pass

for client, kind in ((Client, Mine), (AsyncClient, AsyncMine)):
    try:
        api = client("https://a.test", transport=kind)
        print("accepted", kind.__name__)
        call = api.request("GET", "/", bytes)
        if client is AsyncClient: asyncio.run(call)
    except Exception as error:
        print(type(error).__name__, error, "| EndpointError:", isinstance(error, EndpointError))
```

```text
accepted Mine
TypeError Mine.send() missing 1 required positional argument: 'request' | EndpointError: False
accepted AsyncMine
TypeError AsyncMine.send() missing 1 required positional argument: 'request' | EndpointError: False
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

### Cause

`refuse_bare_class` asks whether `send` can be called with one argument (`shape.bind(None)`, `endpoint/src/endpoint/transports/checks.py:52`). A wrapper taking `*args, **kwargs` can always be, and `follow_wrapped=False` hides the real signature.

### Context

- **Known as U-86**, run in both modes.
- **Callers:** `require_sync` and `require_async`, once per client.
- **Same fault elsewhere:** none. `check_methods` (`endpoint/src/endpoint/clients/checks.py:56`), used for a cache or retry policy, already asks how the method was declared.
- **Must keep working:** `test_a_class_that_sends_without_an_instance_is_a_transport` (static and class methods) and `test_a_transport_class_is_refused`, both in `endpoint/tests/test_transports.py`.
- **Useful:** learning l-4b4af2e0 rules out refusing every transport class. This does not. `transports` sits below `clients` and cannot import `check_methods`.

### Fix

Read the signature under a decorator, but only where `send` is a plain method.

```python
from inspect import (
    iscoroutinefunction,
    getattr_static,
    isfunction,
    signature,
)

# in refuse_bare_class
# A decorator's `*args` hides `self`. Followed for a plain method only: a
# static one may be given an argument by its decorator.
is_plain = isfunction(getattr_static(transport, "send", None))
try:
    shape = signature(send, follow_wrapped=is_plain)
```

- **Tried:** yes; both classes are refused when the client is made. Run with every other code fix of these nine reports, engine.hops-02, messages.options-02 and engine.exchange-01 (a) in one scratch copy: the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and on 3.12 with httpx2 2.0.0, once `test_a_broken_exchange_is_a_transport_error` is changed as transports.httpx_messages-01 says. Ruff, mypy and pyright are clean. Static and class methods, a static method whose decorator supplies an argument, a `send` from a metaclass, a `functools.partial` and a plain `def send(request)` without `self` all still work, decorated or not.
- **Behavior changes:** none for a transport that works, but for one rare case: a plain function without `self` whose `functools.wraps` decorator supplies an argument.
- **Trade-offs:** a decorator without `functools.wraps` hides everything, so that class is still accepted and fails on the first call as today.
- **Rejected:** refusing every class whose `send` is a plain function: it also catches a decorator without `functools.wraps`, but ends `def send(request)` in a class, which works today. `follow_wrapped=True` for all: it refuses a static method whose decorator supplies an argument.

### Test

In `endpoint/tests/test_transports.py`, beside `test_a_transport_class_is_refused`: a class for each mode whose `send` has a `functools.wraps` decorator taking `*args, **kwargs`. Making the client raises `ConfigurationError` matching "is a class". Add a class with a plain `def send(request)` to `test_a_class_that_sends_without_an_instance_is_a_transport`.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown.
- **Replaced the fix.** The first one refused every class with a plain `send`, and so `def send(request)` without `self`, which works today. The new one is one changed argument and keeps it.
- Ran eleven kinds of class before and after: only the decorated method changes.

## transports.checks-02: On Python 3.14, a transport class is met with a raw `NameError` when `send` has an annotation imported for type checking only

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/checks.py`, `refuse_bare_class`
- Files: `endpoint/src/endpoint/transports/checks.py`, `endpoint/tests/test_late_annotations.py`
- Depends: none
- After: transports.checks-01
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A module without `from __future__ import annotations` names a type in `send` that it imports only under `TYPE_CHECKING`, which Python 3.14 allows. The class is then given as the transport.

- **Actual:** `NameError` when the client is made, for a parameter or a return annotation. A class with a static or class method `send`, which works as a transport, cannot be used; a class passed by mistake does not get "is a class".
- **Expected:** those are accepted and a plain one refused with `ConfigurationError`.
- **Who meets it:** only a class passed as the transport, on 3.14. Instances are not affected. It fails visibly.

### Evidence

```python
from endpoint import Client, Response

class Static:
    @staticmethod
    def send(request: Later): return Response(200)
    @staticmethod
    def close(): pass

Client("https://a.test", transport=Static).request("GET", "/", bytes)
```

Python 3.14.3: `NameError: name 'Later' is not defined`, on dd0235d and on f790ab6. On 3.12 the module itself does not import, so this is 3.14 only.

### Cause

`inspect.signature` evaluates annotations on 3.14, and only `TypeError` and `ValueError` are caught.

### Context

- **Callers:** `require_sync` and `require_async`
- **Same fault elsewhere:** none found: `signature_of` (`binding/hints.py`) already asks without evaluating. `transports` cannot use it: it sits below `binding`, and it takes no `follow_wrapped`.
- **Must keep working:** transports.checks-01: a decorated `send(self, ...)` class is refused; one whose decorator supplies an argument is accepted.

### Fix

Pass `annotation_format=Format.STRING` on 3.14 to both `signature` calls of `refuse_bare_class`, through one helper, as `signature_of` does.

- **Tried:** yes: static and class methods work, a plain or decorated `send(self, ...)` is refused
- **Behavior changes:** none else
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_late_annotations.py`, which leaves out the `__future__` import (`test_transports.py` has it, so nothing is evaluated there), on 3.14, both modes: a class with a static `send` whose annotation does not resolve is accepted, a plain one refused.

### Verified

- Ran the script on 3.14.3: `NameError` from `inspect.signature` on f790ab6's tree and on the base. Class method, `def send(request)`, plain, decorated and return-only annotations fail the same way; an instance does not.
- Intended? No: `docs/operations.md` says a type-only annotation raises for a declared operation, not for a transport.
- Severity low: unusual use that fails visibly.
- With the fix, the test failed before and passes after. The kinds of class of transports.checks-01 behave as before it on 3.14, 3.12 and httpx2 2.0.0.
- **Corrected:** **Files** and **Test** (the test file), **Problem** and **Context**.

## Checked

- Every problem looked at here became a finding or proved wrong.
