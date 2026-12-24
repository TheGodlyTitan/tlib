# Module: testing.sent_headers

- Stage: verified
- File: endpoint/src/endpoint/testing/sent_headers.py

## testing.sent_headers-01: A test can pass saying a credential was not sent, when it was, by asking `headers.keys()`, `items()`, `copy()` or `pop()`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/sent_headers.py:11-35`, `SentHeaders`
- Files: `endpoint/src/endpoint/testing/sent_headers.py`, `endpoint/tests/test_testing.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A test of a mock transport checks that a credential header was not sent. `"X-Api-Key" not in call.headers` is right, but the same question through `.keys()`, `.items()`, `.copy()` or `.pop()` depends on case.
When the header went out as `x-api-key`, the assertion passes.

- **Actual:** all four say the header is absent; the server receives it, and HTTP header names ignore case.
- **Expected:** the same answer as `in headers`. The class docstring says a lookup that ignored case only for some names "would let `assert \"Authorization\" not in headers` pass for a sent header".
- **Who meets it:** a test that asks through one of these and spells the name otherwise than the code under test did. `in headers` is the usual form and works, so this is unusual use. It goes wrong silently, but no caller, example or test is shown to ask this way, and hunt 001 rated the same fault in `in` low (testing.router-02): low. Not serious: nothing is sent or shown, only a test's own check is wrong.

### Evidence

```python
from endpoint import Client, Response
from endpoint.testing import MockTransport

mock = MockTransport(fallback=lambda request: Response(200))
with Client(host="https://h.test", transport=mock, headers={"x-api-key": "SECRET"}) as api:
    api.request("GET", "/x", bytes)
sent = mock.last.headers
print("sent", sent)
print("not in headers         ", "X-Api-Key" not in sent)
print("not in headers.keys()  ", "X-Api-Key" not in sent.keys())
print("not in headers.items() ", ("X-Api-Key", "SECRET") not in sent.items())
print("not in headers.copy()  ", "X-Api-Key" not in sent.copy())
print("headers.pop() is None  ", sent.pop("X-Api-Key", None) is None)
```

```text
sent {'x-api-key': 'SECRET'}
not in headers          False
not in headers.keys()   True
not in headers.items()  True
not in headers.copy()   True
headers.pop() is None   True
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0: the same output. The recorded headers of `AsyncMockTransport` behave the same, run too.

### Cause

`SentHeaders` is a `dict` subclass that overrides `__getitem__`, `__contains__` and `get` only (`sent_headers.py:18-27`). `dict`'s own `keys`, `items`, `copy` and `pop` do not call them.

### Context

- Known as U-33. Left from testing.router-02 of hunt 001.
- **Callers:** `endpoint/src/endpoint/testing/router.py:128` builds it for both mock transports. Tests and examples read `call.headers` with `in`, `get`, `[]` and `.items()` (`endpoint/tests/test_execution.py:1383`).
- **Same fault elsewhere:** `dict(headers)`, `{**headers}`, `set(headers)`, `list(headers)` and `headers | {}` also give plain, case-sensitive objects. Those are copies into another type, which the docstring says behave as a `dict`; they stay.
- **Must keep working:** It still compares equal to a plain `dict` and serialises with `json.dumps`; names iterate as sent (`test_a_recorded_header_is_found_in_any_case`, `endpoint/tests/test_testing.py:74`).
- **Useful:** `collections.abc.KeysView` and `ItemsView` answer `in` through `__contains__` and `__getitem__`, which already ignore case.

### Fix

Return the `abc` views, and route `copy` and `pop` through the same lookup.

```python
def keys(self) -> KeysView[str]:  # type: ignore[override]
    """Return the names, a test for one ignoring case."""
    return KeysView(self)

def items(self) -> ItemsView[str, str]:  # type: ignore[override]
    """Return the pairs, a test for one ignoring the name's case."""
    return ItemsView(self)

def copy(self) -> SentHeaders:
    """Return a copy that ignores case too."""
    return SentHeaders(self)

def pop(self, name: str, *default: Any) -> Any:
    """Remove and return the value sent under `name` in any case."""
    return super().pop(self.spelling(name), *default)
```

- **Tried:** yes. The script then prints `False` on every line. `json.dumps`, `list`, `==` with `dict` and with `dict_items`, and `pop` with a default were checked. Run with every code and docstring sketch of this area in one scratch copy: the full suite passes on 3.14 (3031 passed) and, with transports.httpx_messages-03's `check_sendable` branch added too, on 3.12 (3023 passed). Mypy and pyright are clean. Ruff is clean.
- **Behavior changes:** `keys()` and `items()` are `abc` views: their `repr` differs, `reversed()` raises `TypeError`, and `&`, `>=` and `isdisjoint` ignore case. `copy()` returns a `SentHeaders`.
- **Trade-offs:** `set(headers)`, `dict(headers)`, `{**headers}`, `headers.keys() - {...}`, `del` and `setdefault` still compare by case. Two `type: ignore` comments are needed.
- **Rejected:** lowercasing the stored names; `call.headers == {"Authorization": ...}` would stop working. A `Mapping` instead of a `dict` was rejected in hunt 001 for breaking equality and serialising.

### Test

In `endpoint/tests/test_testing.py`, extend `test_a_recorded_header_is_found_in_any_case`: record `x-api-key`, assert `"X-Api-Key"` is in `keys()`, in `copy()`, `("X-Api-Key", value)` is in `items()`, and `pop("X-API-KEY")` returns the value.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown.
- With the fix, compared with a `dict` of the same headers: order of `keys`, `items` and `values`, equality with a `dict` and between views, `{**h}`, `dict(h)`, `json.dumps`, `pop` with a default all agree. `deepcopy` and `pickle` keep the class. `in`, `keys()` and `items()` answer as the real `Headers` does; names still iterate as sent, where `Headers` lowercases them.
- Full suite on 3.12, 3.14 and httpx2 2.0.0, ruff, mypy, pyright: clean.
- **Lowered to low** for want of a caller.

## Checked

- Every problem looked at here became a finding or proved wrong.
