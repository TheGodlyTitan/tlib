# Module: transports.checks

- Stage: verified
- File: endpoint/src/endpoint/transports/checks.py

## transports.checks-01: A transport class passed instead of an instance is accepted

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/checks.py:41`, `endpoint/src/endpoint/transports/checks.py:65`. `require_sync` line 41 and `require_async` line 65
- Files: `endpoint/src/endpoint/transports/checks.py`, `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Client(transport=HTTPXTransport)`, without the parentheses, is accepted. The class has `send` and `close`, so `isinstance` passes. The first call then fails with a raw `TypeError` that does not name the mistake.

### Evidence

Python 3.14, httpx2 2.18.1 and 2.0.0.
```python
for cls, kind in ((Client, HTTPXTransport), (AsyncClient, AsyncHTTPXTransport)):
    api = cls(host=url, transport=kind)          # accepted
    api.request("GET", "/get", dict)             # (awaited for AsyncClient)
```
```
TypeError HTTPXTransport.send() missing 1 required positional argument: 'request'
TypeError AsyncHTTPXTransport.send() missing 1 required positional argument: 'request'
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/checks.py:40-42`:

```python
    """
    if not isinstance(transport, SyncTransport):
        raise ConfigurationError(
```

`endpoint/src/endpoint/transports/checks.py:64-66`:

```python
    """
    if not isinstance(transport, AsyncTransport):
        raise ConfigurationError(
```

### Context

- **Callers:** `require_sync` is used at `endpoint/src/endpoint/clients/client.py:55`; `require_async` is used at `endpoint/src/endpoint/clients/async_client.py:50`. Found by searching for the name.
- **Related findings:** clients.checks-02.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- transports.checks-01 and clients.checks-02. Chosen: Two separate checks. Why: `transports` sits below `clients` and cannot import from it.

**The verifier's correction. It wins over the first proposal below:**

None to the code. It stays apart from clients.checks-02: transports sits below clients and cannot import `check_object`.

**First proposal:**

In both functions, before the `isinstance` test:
```python
if isinstance(transport, type):
    raise ConfigurationError(
        f"{transport.__name__} is a class; pass an instance of it",
    )
```

**Trade-offs and behavior changes:**

A class whose `send` and `close` are static or class methods would now be refused. None exists in `src`, `tests` or `examples` (grep for `transport=`). Full `tests` and `examples`, ruff and mypy pass with the fix. It runs once per client.

### Test

```python
@pytest.mark.parametrize("client, kind", [(BLOCKING, HTTPXTransport), (AWAITED, AsyncHTTPXTransport)])
def test_a_transport_class_is_refused(client, kind):
    with pytest.raises(ConfigurationError, match="is a class"):
        client.client(host="https://a.test", transport=kind)
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- raw `TypeError` in both modes on httpx2 2.0.0 and 2.18.1; with the fix both are refused when the client is made

## Considered

- Only `send` is checked for being awaitable, not `close` or `stream`. A wrong one fails with a `TypeError` that names it, or a `RuntimeWarning`, and the protocols declare the right form.
- A sync wrapper that returns a coroutine is refused by `AsyncClient`. The message and `docs/guides/extending.md` both say `send` must be a coroutine function.

Every mutation tried is in `../original/modules/transports.checks.md`.

## Minor

- none

## Unproven

- none
