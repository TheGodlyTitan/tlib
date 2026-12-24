# params.query
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## params.query-01: Nothing tests what `send_none` does, or that `spread` drops `None`
- Verdict:   revised -- real gap, but a duplicate: the test of operations.arguments-03 fails on mutations 9, 10 and 11
- Final severity: low
- Correction: No test of its own is needed. The code under test is `operations/arguments.py`.
- Owner: operations.arguments-03
- Where:     `Query.send_none` and `Query.spread`, `params/query.py` lines 24-33 (behaviour in `operations/arguments.py` lines 157-158 and 171)
- Type:      test
- Severity:  low
- Problem:   `Query` documents "Whether a `None` value is sent as an empty parameter" and "Fields left `None` are omitted". No test checks either. A change that breaks them passes the suite, and every SDK using `send_none=True` or spreading a mapping would be affected. No example uses `send_none`.
- Evidence:  Mutations 9, 10 and 11 below each pass the full `tests` folder (1603 passed, 1 skipped). `grep -rn send_none snapshot/tests` matches only the recorded public interface, `public_interface.txt`. The test below passes on the real code and fails on each of the three mutants.
- Fix:       Add a test, for example to `tests/test_declarations.py`:

  ```python
  from typing import Annotated, Any

  from endpoint import Client, Namespace, Query, namespace, operation
  from endpoint.testing import MockTransport
  from endpoint.messages import Response


  class Items(Namespace[dict]):
      PATH = "/items"

      @operation.get("/")
      def search(
          self,
          cursor:  Annotated[str | None, Query(send_none=True)] = None,
          filters: Annotated[dict[str, Any] | None, Query(spread=True)] = None,
      ) -> None: ...


  class Api(Client):
      HOST = "https://api.test"

      @namespace()
      def items(self) -> Items: ...


  def test_send_none_and_spread_omission():
      transport = MockTransport(fallback=lambda r: Response(204, {}, b"", r))
      api = Api(transport=transport)
      api.items.search(filters={"q": "x", "page": None})
      assert transport.last.query_map == {"cursor": [""], "q": ["x"]}
  ```

  The spread argument here uses a mapping on purpose. A dataclass already loses its `None` fields in the adapter, so it cannot catch mutation 10.
- Trade-off: None. Only a test is added. Added as `tests/test_query_marker.py` in a copy: 1604 passed, 1 skipped on 3.14; 1602 passed, 3 skipped on 3.12; ruff and mypy pass.
- Test:      The test above.

## Elsewhere
### params.query-E1: `Query(spread=True, send_none=True)` sends the Python parameter name
- Verdict:   confirmed -- output rerun on 3.12 and 3.14; operations.arguments-01 covers it with the same fix
- Final severity: low
- Owner: operations.arguments-01
- Module:    operations.arguments
- Severity:  low
- Problem:   A spread argument sends no name of its own (`check_wire_names` says so). But when its value is `None`, `encode_argument` sends `(spec.wire, "")`. With the default `= None`, every call that omits the argument sends an unknown `filters=` to the API. No example combines the two flags.
- Evidence:  Script (same output on 3.12 and 3.14):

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

### params.query-E2: Spreading `bytes` lets a raw `JSONDecodeError` escape
- Verdict:   confirmed -- output rerun on 3.12 and 3.14; operations.arguments-02 covers it with the same fix
- Final severity: low
- Owner: operations.arguments-02
- Module:    operations.arguments
- Severity:  low
- Problem:   `encode_argument` promises `RequestValidationError` for a spread value that is not a model or mapping. `StdlibAdapter.encode` returns `bytes` unchanged, so `to_builtins` runs `json.loads` on them. Non-JSON bytes raise `json.JSONDecodeError`, which is not an Endpoint error. This needs a caller to pass bytes where a model or mapping belongs, so it is rare.
- Evidence:  With `b` declared as `filters: Annotated[Any, Query(spread=True)] = None`, on 3.12 and 3.14: `api.n.b(b"abc")` gives `JSONDecodeError Expecting value: line 1 column 1 (char 0)`. `api.n.b("abc")` gives `RequestValidationError`.

  Fix, in `operations/arguments.py` line 162:

  ```python
  raw    = isinstance(value, bytes)
  fields = value if raw else to_builtins(runtime, value)
  ```

  Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Difference in output: non-JSON bytes now raise `RequestValidationError`. Bytes holding a JSON object, such as `b'{"x":1}'`, are sent as `x=1` today and would now be refused too. The docstrings do not promise that form. Cost: one `isinstance` on the spread path only; `timeit` showed no change beyond noise (about 10%). Test: `pytest.raises(RequestValidationError)` around the `b"abc"` call.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | none (unmutated copy) | full `tests` | 1603 passed, 1 skipped | baseline |
| 1 | query.py 31 | default `style` to `COMMA` | full `tests` | caught (8 failed) | - |
| 2 | query.py 32 | default `send_none` to `True` | full `tests` | caught (4 failed) | - |
| 3 | query.py 33 | default `spread` to `True` | full `tests` | caught (94 failed) | - |
| 4 | query.py 37 | `location` returns `HEADER` | full `tests` | caught (40 failed) | - |
| 5 | query.py 15 | remove `frozen=True` | full `tests` | does not import (a frozen base), so not counted | - |
| 6 | query.py 15 | remove `slots=True` | full `tests` | survived | Only memory layout changes. No behaviour depends on it. |
| 7 | query.py 31-32 | swap the order of `style` and `send_none` | full `tests` | caught (1 failed, public interface) | - |
| 8 | query.py 35 | remove `@property` on `location` | full `tests` | caught (58 failed) | - |
| 9 | arguments.py 158 | `None` always returns `[]`, so `send_none` is ignored | full `tests` | survived | params.query-01 |
| 10 | arguments.py 171 | remove `if item is not None` from the spread | full `tests` | survived | params.query-01 |
| 11 | query.py 34 | add `__post_init__` forcing `send_none` to `False` | full `tests` | survived | params.query-01 |

## Considered and kept
- A `None` inside a mapping is sent as `name[key]=`, even with `send_none=False` (`ids[gte]=`, or `w[u]=` from a nested mapping in a spread). `send_none` is about the argument, and `flatten_pairs` documents that a nested `None` is written as empty text. A nested dataclass drops its `None` fields, so only plain mappings behave this way. No example passes a mapping as a query value.
- A spread mapping holding a class with its own `__str__` raises `RequestEncodingError` ("Sku is not JSON serialisable"), although the same object works as a direct argument. `to_builtins` states that spread values are written as the same model's JSON body would be, and the body refuses it too.
- The docstring says `style` applies to "a list, tuple or set". `is_collection` also takes other sequences and iterators. Nothing is misled: they are treated the same way.
- `alias` is ignored when `spread` is set. A spread argument has no name of its own, which is the meaning of `spread`. The one exception is params.query-E1.
- `style` is not checked when the marker is built, so `Query(style="csv")` fails only at call time. The annotation is `QueryStyle`, so a type checker rejects it.
- `Query` holds three fields and `location`. It belongs in `params` beside the other markers, and its only dependency is `QueryStyle`, which `messages` owns because the encoder uses it.

## Unproven
None.
