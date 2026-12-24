# Module: operations.arguments

- Stage: verified
- File: endpoint/src/endpoint/operations/arguments.py

## operations.arguments-01: `Query(spread=True, send_none=True)` sends the Python parameter name

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/arguments.py:158`. `encode_argument`, line 158
- Files: `endpoint/src/endpoint/operations/arguments.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From params.query-E1 (this fault). A spread argument sends no name of its own, but when it is `None`, `send_none` sends `(spec.wire, "")`. With the default `= None`, every call that omits it sends an unknown `filters=`. No example combines the two flags.

### Evidence

Same on 3.12 and 3.14. `SETUP` is the script below; findings here and in operations.base reuse it.

```python
from typing import Annotated, Any
from endpoint import Client, Header, Namespace, namespace, operation, Query, Response
from endpoint.testing import MockTransport

def nxt(page, sent): return {"after": "2"} if sent["after"] is None else None

class N(Namespace):
    PATH = "/n"
    @operation.get("/a")
    def a(self, filters: Annotated[Any, Query(spread=True, send_none=True)] = None) -> None: ...
    @operation.get("/b")
    def b(self, filters: Annotated[Any, Query(spread=True)] = None) -> None: ...
    @operation("get", "/l")
    def low(self) -> None: ...
    @operation.get("/e", errors={"404": KeyError})
    def e(self) -> None: ...
    @operation.get("/h", next_page=nxt)
    def h(self, fields: Annotated[Any, Header(encoder=",".join)] = None,
          after: str | None = None) -> dict: ...

class Api(Client):
    HOST = "https://api.test"
    @namespace()
    def n(self) -> N: ...

t = MockTransport(fallback=lambda r: Response(
    200, {"content-type": "application/json"}, b"{}", r))
api = Api(transport=t)

api.n.a(); print(t.last.query)
# (("filters", ""),)
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/arguments.py:157-159`:

```python
    if value is None:
        return [(spec.wire, "")] if marker.send_none else []
    if not marker.spread:
```

### Context

- **Callers:** `encode_argument` is used at `endpoint/src/endpoint/operations/arguments.py:88`. Found by searching for the name.
- **Same fault elsewhere:** also reported as params.query-E1, below.

**params.query-E1, seen from `params.query`: `Query(spread=True, send_none=True)` sends the Python parameter name**

A spread argument sends no name of its own (`check_wire_names` says so). But when its value is `None`, `encode_argument` sends `(spec.wire, "")`. With the default `= None`, every call that omits the argument sends an unknown `filters=` to the API. No example combines the two flags.

Verdict: confirmed -- output rerun on 3.12 and 3.14; operations.arguments-01 covers it with the same fix

Script (same output on 3.12 and 3.14):

```python
class N(Namespace[dict]):
    PATH = "/n"
    @operation.get("/a")
    def a(self, filters: Annotated[Any, Query(spread=True, send_none=True)] = None) -> None: ...

class Api(Client):
    HOST = "https://api.test"
    @namespace()
    def n(self) -> N: ...

t = MockTransport(fallback=lambda r: Response(204, {}, b"", r))
Api(transport=t).n.a()
print(t.last.url, t.last.query_map)
# https://api.test/n/a {'filters': ['']}
```

Fix, in `operations/arguments.py` line 158:

```python
return [(spec.wire, "")] if marker.send_none and not marker.spread else []
```

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. The only difference in output is for both flags with a `None` value: before `filters=`, after nothing. Cost: the new check runs only when the value is `None` and `send_none` is set. `timeit` of `encode_argument` for that case went from 195 ns to 205 ns. Test: call an operation declared as above with no argument and assert `query_map == {}`.

### Fix

```python
if value is None:
        empty = marker.send_none and not marker.spread
        return [(spec.wire, "")] if empty else []
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. The only output that differs is both flags with `None`: nothing is sent instead of `filters=`. No public API change. The extra test runs only for a `None` value; `timeit` of that path: 282 ns before, 286 ns after.

### Test

`api.n.a()` and assert `t.last.query == ()`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- sends `filters=` on 3.12 and 3.14; fix alone passes suite, ruff, mypy; it is params.query-E1 (this fault) with the same fix

## operations.arguments-02: Spreading `bytes` lets a raw `JSONDecodeError` escape

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/arguments.py:162`. `encode_argument`, line 162
- Files: `endpoint/src/endpoint/operations/arguments.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From params.query-E2 (this fault). The docstring promises `RequestValidationError` for a value that is not a model or mapping. `StdlibAdapter.encode` returns `bytes` unchanged, so `to_builtins` parses them as JSON. It needs a caller to pass bytes by mistake.

### Evidence

With `SETUP` of 01, on 3.12 and 3.14:

```python
api.n.b(b"abc")      # JSONDecodeError Expecting value: line 1 column 1 (char 0)
api.n.b(b'{"x":1}')  # sends x=1
api.n.b("abc")       # RequestValidationError
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/arguments.py:161-163`:

```python

    fields = to_builtins(runtime, value)
    if not isinstance(fields, dict):
```

### Context

- **Callers:** `encode_argument` is used at `endpoint/src/endpoint/operations/arguments.py:88`. Found by searching for the name.
- **Same fault elsewhere:** also reported as params.query-E2, below.

**params.query-E2, seen from `params.query`: Spreading `bytes` lets a raw `JSONDecodeError` escape**

`encode_argument` promises `RequestValidationError` for a spread value that is not a model or mapping. `StdlibAdapter.encode` returns `bytes` unchanged, so `to_builtins` runs `json.loads` on them. Non-JSON bytes raise `json.JSONDecodeError`, which is not an Endpoint error. This needs a caller to pass bytes where a model or mapping belongs, so it is rare.

Verdict: confirmed -- output rerun on 3.12 and 3.14; operations.arguments-02 covers it with the same fix

With `b` declared as `filters: Annotated[Any, Query(spread=True)] = None`, on 3.12 and 3.14: `api.n.b(b"abc")` gives `JSONDecodeError Expecting value: line 1 column 1 (char 0)`. `api.n.b("abc")` gives `RequestValidationError`.

Fix, in `operations/arguments.py` line 162:

```python
raw    = isinstance(value, bytes)
fields = value if raw else to_builtins(runtime, value)
```

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Difference in output: non-JSON bytes now raise `RequestValidationError`. Bytes holding a JSON object, such as `b'{"x":1}'`, are sent as `x=1` today and would now be refused too. The docstrings do not promise that form. Cost: one `isinstance` on the spread path only; `timeit` showed no change beyond noise (about 10%). Test: `pytest.raises(RequestValidationError)` around the `b"abc"` call.

### Fix

```python
raw    = isinstance(value, bytes)
    fields = value if raw else to_builtins(runtime, value)
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Two differences: non-JSON bytes raise `RequestValidationError`; bytes holding a JSON object, sent as fields today, are refused too. The docstrings do not promise that form. `bytearray` and `memoryview` already raise `RequestEncodingError` and are unchanged. The check is on the spread path only.

### Test

`pytest.raises(RequestValidationError)` around `api.n.b(b"abc")`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- `JSONDecodeError` on 3.12 and 3.14; fix alone passes suite, ruff, mypy; it is params.query-E2 (this fault) with the same fix

## operations.arguments-03: Nothing tests `send_none`, `None` spread fields or a spread `encoder=`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/arguments.py:157-171`. `encode_argument`, lines 157-171
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Query(send_none=True)` is public and documented in `docs/operations.md`. It can stop working, spread models can start sending `None` fields (`examples/open_meteo` spreads an optional model), and a spread encoder can be ignored, all with `tests` green.

### Evidence

Mutations 12, 13 and 15 survive. The test below passes on the unchanged source and fails under each.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 12 | 158 | `send_none` ignored | `tests` (all) | survived | operations.arguments-03 |
| 13 | 169 | `None` spread fields sent | `tests` (all) | survived | operations.arguments-03 |
| 15 | 170 | Spread ignores `encoder` | `tests` (all) | survived | operations.arguments-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/operations/arguments.py:156-171`:

```python

    if value is None:
        return [(spec.wire, "")] if marker.send_none else []
    if not marker.spread:
        return encode_query(spec.wire, value, marker.style, marker.render)

    fields = to_builtins(runtime, value)
    if not isinstance(fields, dict):
        raise RequestValidationError(
            f"argument {spec.name!r} spreads into query parameters, so it "
            f"must be a model or a mapping, got {type(value).__name__}",
        )
    return [
        pair for name, item in fields.items() if item is not None
        for pair in encode_query(name, item, marker.style, marker.render)
    ]
```

### Context

- **Callers:** `encode_argument` is used at `endpoint/src/endpoint/operations/arguments.py:88`. Found by searching for the name.
- **Related findings:** params.query-01.

### Fix

Add to `tests`:

```python
def test_send_none_and_spread_fields():
    class Items(Namespace):
        PATH = "/i"

        @operation.get("/")
        def find(
            self,
            tag:     Annotated[str | None, Query(send_none=True)] = None,
            filters: Annotated[Any, Query(spread=True, encoder="<{}>".format)] = None,
        ) -> None: ...

    class Api(Client):
        HOST = "https://api.test"

        @namespace()
        def items(self) -> Items: ...

    t = MockTransport(fallback=lambda r: Response(204, {}, b"", r))
    Api(transport=t).items.find(filters={"a": 1, "b": None})
    assert t.last.query == (("tag", ""), ("a", "<1>"))
```

**Trade-offs and behavior changes:**

None: a test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- mutations 12, 13, 15 pass `tests` and each fails the proposed test; it also owns the test of params.query-01

## Considered

- The missing-placeholder check (lines 98-106) repeats one in `PathTemplate.render`. It gives the method and says to use `.bind()`.
- An explicit `None` for a bound path parameter overrides the bound value and is reported as missing. `binding.arguments` keeps the bound value only when the argument is omitted, which is what the docstring says ("the call did not supply").
- The unnamed error for `None` on a parameter a mount fixed comes from `check_fixed`; messages.segments-02 covers it.
- `encode_path` runs on the bound value even when the call replaces it. `check_fixed` needs both written alike (I-006).

Every mutation tried is in `../original/modules/operations.arguments.md`.

## Minor

- none

## Unproven

- none
