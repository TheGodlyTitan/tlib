# operations.arguments
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## operations.arguments-01: `Query(spread=True, send_none=True)` sends the Python parameter name
- Verdict:   confirmed -- sends `filters=` on 3.12 and 3.14; fix alone passes suite, ruff, mypy; it is params.query-E1 with the same fix
- Final severity: low
- Where:     `encode_argument`, line 158
- Type:      bug
- Severity:  low
- Problem:   From params.query-E1. A spread argument sends no name of its own, but when it is `None`, `send_none` sends `(spec.wire, "")`. With the default `= None`, every call that omits it sends an unknown `filters=`. No example combines the two flags.
- Evidence:  Same on 3.12 and 3.14. `SETUP` is the script below; findings here and in operations.base reuse it.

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

- Fix:       

```python
if value is None:
        empty = marker.send_none and not marker.spread
        return [(spec.wire, "")] if empty else []
```

- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. The only output that differs is both flags with `None`: nothing is sent instead of `filters=`. No public API change. The extra test runs only for a `None` value; `timeit` of that path: 282 ns before, 286 ns after.
- Test:      `api.n.a()` and assert `t.last.query == ()`.

## operations.arguments-02: Spreading `bytes` lets a raw `JSONDecodeError` escape
- Verdict:   confirmed -- `JSONDecodeError` on 3.12 and 3.14; fix alone passes suite, ruff, mypy; it is params.query-E2 with the same fix
- Final severity: low
- Where:     `encode_argument`, line 162
- Type:      bug
- Severity:  low
- Problem:   From params.query-E2. The docstring promises `RequestValidationError` for a value that is not a model or mapping. `StdlibAdapter.encode` returns `bytes` unchanged, so `to_builtins` parses them as JSON. It needs a caller to pass bytes by mistake.
- Evidence:  With `SETUP` of 01, on 3.12 and 3.14:

```python
api.n.b(b"abc")      # JSONDecodeError Expecting value: line 1 column 1 (char 0)
api.n.b(b'{"x":1}')  # sends x=1
api.n.b("abc")       # RequestValidationError
```

- Fix:       

```python
raw    = isinstance(value, bytes)
    fields = value if raw else to_builtins(runtime, value)
```

- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Two differences: non-JSON bytes raise `RequestValidationError`; bytes holding a JSON object, sent as fields today, are refused too. The docstrings do not promise that form. `bytearray` and `memoryview` already raise `RequestEncodingError` and are unchanged. The check is on the spread path only.
- Test:      `pytest.raises(RequestValidationError)` around `api.n.b(b"abc")`.

## operations.arguments-03: Nothing tests `send_none`, `None` spread fields or a spread `encoder=`
- Verdict:   confirmed -- mutations 12, 13, 15 pass `tests` and each fails the proposed test; it also owns the test of params.query-01
- Final severity: low
- Where:     `encode_argument`, lines 157-171
- Type:      test
- Severity:  low
- Problem:   `Query(send_none=True)` is public and documented in `docs/operations.md`. It can stop working, spread models can start sending `None` fields (`examples/open_meteo` spreads an optional model), and a spread encoder can be ignored, all with `tests` green.
- Evidence:  Mutations 12, 13 and 15 survive. The test below passes on the unchanged source and fails under each.
- Fix:       Add to `tests`:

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

- Trade-off: None: a test only; checked it passes with no source change.
- Test:      The test above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 76 | Skip `check_fixed` | `tests` (all) | caught |  |
| 2 | 72 | Bound value not encoded | `tests` (all) | caught |  |
| 3 | 75 | Supplied path value not encoded | `tests` (all) | caught |  |
| 4 | 137 | Encoder also gets `None` | `tests` (all) | caught |  |
| 5 | 90 | `None` header not skipped | `tests` (all) | caught |  |
| 6 | 96 | Marker's `media_type` ignored | `tests` (all) | caught |  |
| 7 | 101 | No missing-placeholder error | `tests` (all) | survived | Only the message changes: `PathTemplate.render` raises the same class, without the method and the `.bind()` hint. Not worth a test |
| 8 | 99 | Falsy path value counts as missing | `tests` (all) | caught |  |
| 9 | 109 | `options` type not checked | `tests` (all) | caught |  |
| 10 | 116 | `Accept` from `media_type` beats `headers=` | `tests` (all) | caught |  |
| 11 | 116 | Operation headers beat argument | `tests` (all) | caught |  |
| 12 | 158 | `send_none` ignored | `tests` (all) | survived | operations.arguments-03 |
| 13 | 169 | `None` spread fields sent | `tests` (all) | survived | operations.arguments-03 |
| 14 | 163 | Spread non-mapping not refused | `tests` (all) | caught |  |
| 15 | 170 | Spread ignores `encoder` | `tests` (all) | survived | operations.arguments-03 |
| 16 | 170 | Spread ignores `style` | `tests` (all) | caught |  |
| 17 | 121 | Component `HOST` ignored | `tests` (all) | caught |  |
| 18 | 127 | `status=` not passed to call | `tests` (all) | caught |  |
| 19 | 128 | `auth` ignored | `tests` (all) | caught |  |
| 20 | 129 | `retry` ignored | `tests` (all) | caught |  |
| 21 | 130 | Stream not requested | `tests` (all) | caught |  |
| 22 | 131 | Error map not passed to call | `tests` (all) | caught |  |
| 23 | 124 | Body dropped | `tests` (all) | caught |  |

Each run used `-x` on the whole `tests` folder. The unmutated copy passed: 1603 passed, 1 skipped.

## Considered and kept
- The missing-placeholder check (lines 98-106) repeats one in `PathTemplate.render`. It gives the method and says to use `.bind()`.
- An explicit `None` for a bound path parameter overrides the bound value and is reported as missing. `binding.arguments` keeps the bound value only when the argument is omitted, which is what the docstring says ("the call did not supply").
- The unnamed error for `None` on a parameter a mount fixed comes from `check_fixed`; messages.segments-02 covers it.
- `encode_path` runs on the bound value even when the call replaces it. `check_fixed` needs both written alike (I-006).

## Unproven
None.
