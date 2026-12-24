# adapters.stdlib
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 0 revised, 0 rejected

## adapters.stdlib-01: A NaN or infinite float is sent as invalid JSON
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass on both; low matches adapters.base-E1
- Final severity: low
- Decision: Refuse NaN and infinity in every adapter? This breaks a server that accepts the bare words (the question of adapters.base-E1).
- Where:     `StdlibAdapter.encode`, line 61
- Type:      bug
- Severity:  low
- Problem:   Elsewhere entry adapters.base-E1, stdlib part; it is correct. JSON has no NaN or Infinity. `encode` writes the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. `ResponseAdapter.encode` promises `RequestEncodingError` for a value JSON cannot carry. This is the default adapter. It is rated low because no example client on it sends computed floats. The combine step should set one policy for all adapters (adapters.dictionary-01, adapters.msgspec-04, adapters.stdlib-E1).
- Evidence:  [RFC 8259 section 6](https://www.rfc-editor.org/rfc/rfc8259#section-6) does not permit them. [Python's `json` docs](https://docs.python.org/3.12/library/json.html#infinite-and-nan-number-values) say the default output is outside the specification. Script, same output on 3.12 and 3.14:

      from endpoint import Client, StdlibAdapter
      from endpoint.testing import MockTransport, Route

      class Api(Client):
          HOST = "https://api.example.com"

      print(StdlibAdapter().encode({"a": [float("-inf")]}))
      t = MockTransport([Route.json("POST", "/x", {})])
      Api(transport=t).request("POST", "/x", dict, body={"price": float("nan")})
      print(t.last.content)

  Output:

      b'{"a": [-Infinity]}'
      b'{"price": NaN}'

- Fix:       The existing `except ValueError` already raises `RequestEncodingError`.

      return json.dumps(
          value, default=plain_value, allow_nan=False,
      ).encode("utf-8")

- Trade-off: NaN and infinite floats are now refused, as values, dataclass fields and dictionary keys. A server that accepted the bare words stops getting them. Other formats that pass through `engine.bodies.to_builtins` change too, and some of those can carry `nan`: a form body `{"price": nan}` was sent as `price=nan`, and a CSV body `[{"price": nan}]` as `price\r\nnan`; both are now refused. So is a single float multipart body. A multipart mapping is unchanged. A query model sent with `spread` goes through the same function (read, not run). `Decimal("NaN")` is still sent as `"NaN"`. `None`, strings, big ints, surrogates, tuple keys and circular values gave the same output as before. No signature changes. Speed is unchanged, because `default=` already builds a new encoder on each call: 2.43 to 2.38 us on 3.12 and 2.75 to 2.77 us on 3.14 for a small body, and no change beyond noise for 1000 rows. Alone, this passes full `tests` on 3.12 and 3.14, ruff on the module and mypy on `src`.
- Test:      Fails today, passes with the fix.

      def test_the_standard_library_adapter_refuses_a_number_json_has_no_word_for():
          with pytest.raises(RequestEncodingError):
              StdlibAdapter().encode({"x": float("nan")})

## adapters.stdlib-02: A very deeply nested request body raises a bare `RecursionError`
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass on both. Same cause as adapters.base-E2; this finding owns the `stdlib.py` line only
- Final severity: low
- Where:     `StdlibAdapter.encode`, line 62
- Type:      bug
- Severity:  low
- Problem:   Elsewhere entries adapters.base-E2 and errors.request-E2, stdlib part; both describe this one `except` and are correct. The error is not an `EndpointError`, so `except EndpointError` misses it. `convert` in this class and `MsgspecAdapter.encode` already handle it.
- Evidence:  Run on 3.12 and 3.14:

      from endpoint import StdlibAdapter
      deep = []
      for _ in range(100_000):
          deep = [deep]
      StdlibAdapter().encode(deep)

  Output: `RecursionError` (3.12: "maximum recursion depth exceeded while encoding a JSON object"; 3.14: "Stack overflow ... while encoding a JSON object"). `Client.request("POST", "/x", dict, body=deep)` ends the same way.
- Fix:

      except (TypeError, ValueError, RecursionError) as exc:

- Trade-off: Code that caught `RecursionError` from this call now gets `RequestEncodingError`, with the original as `__cause__`. The other probe outputs did not change, and successful calls run the same code. `AdapterRegistry` still raises a bare `RecursionError`, from its own walk before this method (adapters.libraries-02). Alone, this passes full `tests` on 3.12 and 3.14, ruff on the module and mypy on `src`.
- Test:      Fails today, passes with the fix.

      def test_the_standard_library_adapter_refuses_a_body_nested_too_deeply():
          deep: list = []
          for _ in range(100_000):
              deep = [deep]
          with pytest.raises(RequestEncodingError):
              StdlibAdapter().encode(deep)

## adapters.stdlib-03: No test checks that a text body is quoted, or that a validation error keeps its cause
- Verdict:   confirmed -- mutants 6, 8 and 12 pass the full `tests` folder and each fails one of the two tests
- Final severity: low
- Where:     `StdlibAdapter.encode`, lines 58-61; `StdlibAdapter.convert`, lines 48-50
- Type:      test
- Severity:  low
- Problem:   `encode` could send a `str` body as raw text instead of a JSON string, and every test would pass. `convert` could drop the cause, although `ResponseValidationError` says it "stays available as `__cause__`". It could also drop the target type from the message.
- Evidence:  Mutations 6, 8 and 12 below survived the full `tests` folder.
- Fix:       Add the two tests below. No source change.
- Trade-off: The first test fixes the quoted form, and the second that the message holds the type's `repr`. Both pass on the current code and ruff passes on them.
- Test:      Each mutation makes one of them fail.

      def test_a_text_body_is_sent_as_a_json_string():
          assert StdlibAdapter().encode("a") == b'"a"'

      def test_a_validation_error_names_the_target_and_keeps_its_cause():
          with pytest.raises(ResponseValidationError, match=r"list\[int\]") as caught:
              StdlibAdapter().convert("x", list[int])
          assert caught.value.__cause__ is not None

## Elsewhere
### adapters.stdlib-E1: `PydanticAdapter.encode` writes NaN and lets `RecursionError` escape
- Verdict:   confirmed -- covered by adapters.pydantic-05 (NaN) and adapters.pydantic-06 (`RecursionError`)
- Final severity: low
- Owner: adapters.pydantic-05, adapters.pydantic-06
- Module:    adapters.pydantic
- Severity:  low
- Problem:   The `adapters.pydantic` part of adapters.base-E1, adapters.base-E2 and errors.request-E2, which are filed under `adapters.stdlib`. Its `encode` has the same `json.dumps` call and `except (TypeError, ValueError)`. The fixes of adapters.stdlib-01 and -02 apply to its lines (not tested there).
- Evidence:  Run on 3.12 and 3.14:

      from endpoint import PydanticAdapter
      a = PydanticAdapter()
      print(a.encode({"x": float("nan")}))
      deep = []
      for _ in range(100_000):
          deep = [deep]
      a.encode(deep)

  Output: `b'{"x": NaN}'`, then `RecursionError`.

## Mutations
The unmutated copy passed (1603 passed, 1 skipped, 3.14). A copy with a syntax error failed to run, so the tests use the copy.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 39 | Remove the empty-body check | full | caught | |
| 2 | 40 | Empty body returns `{}` | full | caught | |
| 3 | 41 | `decode` returns parsed JSON without building it | full | caught | |
| 4 | 47 | `Mismatch` not caught | full | caught | |
| 5 | 48 | `Mismatch` becomes `RequestEncodingError` | full | caught | |
| 6 | 49 | Message drops the target type | full | survived | adapters.stdlib-03. A first run failed only on the timing test noted under Unproven |
| 7 | 49 | Message drops the reason | full | caught | |
| 8 | 50 | `Mismatch` raised `from None` | full | survived | adapters.stdlib-03 |
| 9 | 51 | `RecursionError` not caught | full | caught | |
| 10 | 52 | `RecursionError` becomes `RequestEncodingError` | full | caught | |
| 11 | 58 | Remove the `bytes` pass-through | full | caught | |
| 12 | 58 | A `str` is also sent raw | full | survived | adapters.stdlib-03 |
| 13 | 61 | No `default=` hook | full | caught | |
| 14 | 61 | Encode as UTF-16 | full | caught | |
| 15 | 61 | `ensure_ascii=False` | full | survived | Does not matter. It is the same JSON in UTF-8, and no page promises escapes |
| 16 | 61 | Compact separators | full | caught | |
| 17 | 61 | `sort_keys=True` | full | caught | |
| 18 | 61 | `skipkeys=True` | full | survived | Does not matter. It is an option the module never set; the refusal of bad values is tested by mutations 21 and 22 |
| 19 | 61 | `check_circular=False` | full | caught | |
| 20 | 61 | `allow_nan=False` | full | survived | adapters.stdlib-01 |
| 21 | 62 | `TypeError` not mapped | full | caught | |
| 22 | 62 | `ValueError` not mapped | full | caught | |
| 23 | 64 | Message drops the type and reason | full | caught | |
| 24 | 65 | Encoding error raised `from None` | full | survived | Does not matter much. No docstring promises a cause for `RequestEncodingError`, and the message holds the reason |

## Considered and kept
- **A `TypedDict` keeps unknown keys**, although the class docstring says "Unknown keys are dropped". That sentence is in the paragraph about dataclass fields, and a `TypedDict` result is the server's own dictionary.
- **A missing `TypedDict` key is not refused.** The docstring and the table in `adapters/__init__.py` promise this for dataclasses only.
- **Every `RecursionError` in `convert` is reported as deep nesting**, even one from a model's `__post_init__`. That case is very unlikely and the cause is kept.
- **`DefinitionError` passes through `convert`.** It is a fault in the declaration, not in the response.
- **Empty content returns `None`** without looking at the target. All shipped adapters do this, and `engine.responses.decode_body` handles empty bodies first.
- **`bytes` are sent unchanged**, although `encode` says it returns JSON. The caller has already encoded them, and a test pins it for every adapter.

## Unproven
- `tests/test_transports.py::test_a_slow_answer_times_out_and_is_repeated[awaited]` failed once during a mutation run, on a change that cannot affect it, and passed on the rerun. It looks timing-dependent. Running it many times under load would settle it.
