# adapters.dictionary
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## adapters.dictionary-01: A NaN or infinite float is sent as invalid JSON
- Verdict:   revised -- reproduced on 3.12 and 3.14 and the fix passes on both; low, as settled under adapters.base-E1: no example or named API sends a float through `DictAdapter`
- Final severity: low
- Correction: Severity only.
- Decision: Refuse NaN and infinity in every adapter? This breaks a server that accepts the bare words (the question of adapters.base-E1).
- Where:     `DictAdapter.encode`, line 38
- Type:      bug
- Severity:  medium
- Problem:   Confirms the `adapters.dictionary` part of adapters.base-E1. JSON has no NaN or Infinity. `encode` writes the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. `ResponseAdapter.encode` promises `RequestEncodingError` for a value JSON cannot carry. Anyone who sends a computed float through `DictAdapter` meets this.
- Evidence:  [RFC 8259 section 6](https://www.rfc-editor.org/rfc/rfc8259#section-6) does not permit Infinity or NaN. [Python's `json` docs](https://docs.python.org/3.12/library/json.html#infinite-and-nan-number-values) say the default output is outside the specification. Script:

      from endpoint import Client, DictAdapter
      from endpoint.testing import MockTransport, Route

      class Api(Client):
          HOST = "https://api.example.com"

      t = MockTransport([Route.json("POST", "/x", {})])
      Api(transport=t, adapter=DictAdapter()).request("POST", "/x", dict, body={"price": float("nan")})
      print(t.last.content)

  Output on 3.12 and 3.14: `b'{"price": NaN}'`. `DictAdapter().encode([float("-inf")])` gives `b'[-Infinity]'`.
- Fix:

      return json.dumps(value, allow_nan=False).encode("utf-8")

  The existing `except ValueError` turns the refusal into `RequestEncodingError`. The same change in the other adapters belongs to the owner of adapters.base-E1.
- Trade-off: A NaN or infinite float (value or dictionary key) is now refused. A server that accepted the bare words stops getting them. It also affects bodies that pass through `engine.bodies.to_builtins` with this adapter: a form body `{"price": nan}` was sent as `price=nan` and is now refused, and so is a single float multipart body (`body=float("inf")`). A multipart mapping such as `{"price": nan}` is unchanged. A CSV body given as one dictionary already failed and now fails with this message. Other odd inputs in the probe gave the same output. A non-default argument makes `json.dumps` build a new encoder each call: a small body went from 2.25 to 2.85 us (3.12) and 2.47 to 3.15 us (3.14), and a 1000-row body did not change beyond noise. No public signature changes. Until the other adapters change, they still send `NaN`. Alone, this passes the full tests on 3.12 and 3.14, ruff and mypy.
- Test:      In `tests/test_adapters.py` (fails before the fix, passes after):

      @pytest.mark.parametrize("number", [float("nan"), float("inf")])
      def test_a_dict_adapter_refuses_a_number_json_lacks(number):
          with pytest.raises(RequestEncodingError):
              DictAdapter().encode({"a": number})

## adapters.dictionary-02: A very deeply nested request body raises a bare `RecursionError`
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass on both. Same cause as adapters.base-E2; this finding owns the `dictionary.py` line only (stdlib-02 and pydantic-06 own theirs)
- Final severity: low
- Where:     `DictAdapter.encode`, line 39
- Type:      bug
- Severity:  low
- Problem:   Confirms the `adapters.dictionary` part of adapters.base-E2 and errors.request-E2 (both describe this one `except`). The error is not an `EndpointError`, so `except EndpointError` misses it. `MsgspecAdapter.encode` already catches it.
- Evidence:  Run on 3.12 and 3.14:

      from endpoint import DictAdapter
      deep = []
      for _ in range(100000): deep = [deep]
      DictAdapter().encode(deep)

  Output: `RecursionError` (3.12: "maximum recursion depth exceeded while encoding a JSON object"; 3.14: "Stack overflow ... while encoding a JSON object"). `Client.request(..., body=deep, adapter=DictAdapter())` ends the same way.
- Fix:

      except (TypeError, ValueError, RecursionError) as exc:

- Trade-off: Code that caught `RecursionError` from this call now gets `RequestEncodingError`, with the original as `__cause__`. The other probe outputs did not change, and successful calls run the same code. Alone, this passes the full tests on 3.12 and 3.14, ruff and mypy.
- Test:      In `tests/test_adapters.py` (fails before the fix, passes after on 3.14):

      def test_a_dict_adapter_refuses_a_body_nested_too_deeply():
          deep: list[Any] = []
          for _ in range(100_000):
              deep = [deep]
          with pytest.raises(RequestEncodingError):
              DictAdapter().encode(deep)

## adapters.dictionary-03: No test checks the bytes `DictAdapter.encode` writes
- Verdict:   confirmed -- mutants 12, 13 and 14 pass the full `tests` folder and each fails the proposed test, which passes unchanged on 3.12 and 3.14
- Final severity: low
- Where:     `DictAdapter.encode`, line 38; `tests/test_adapters.py` `test_plain_values_become_json`
- Type:      test
- Severity:  low
- Problem:   The only test of the output decodes it with `json.loads`, which also reads UTF-16. A string body is never tried. So the adapter could send UTF-16, or send a `str` body as raw text instead of a JSON string, and every test would pass.
- Evidence:  Mutations 12, 13 and 14 below survived the full `tests` folder.
- Fix:       Add the test below. No source change.
- Trade-off: The test fixes the ASCII-escaped form, so a deliberate move to raw UTF-8 output would need it updated. It passes on the current code, ruff passes on the test file.
- Test:      It fails under each of mutations 12, 13 and 14:

      def test_a_dict_adapter_writes_ascii_json():
          assert DictAdapter().encode("é") == b'"\\u00e9"'

## Elsewhere
None.

## Mutations
Each was run on a copy with Python 3.14, on `tests/test_adapters.py` and `tests/test_formats.py`, then on the full `tests` folder if it survived those. The unmutated copy passed (1603 passed, 1 skipped). A deliberately broken module made pytest fail.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 27 | Drop the empty-body check | adapters+formats | caught | |
| 2 | 27 | Empty body gives `b""` | adapters+formats | caught | |
| 3 | 27 | Empty body gives `{}` | adapters+formats | caught | |
| 4 | 27 | A blank body counts as empty (`content.strip()`) | full | survived | A whitespace-only body is a rare, odd input. No documented promise beyond "empty". |
| 5 | 27 | `json.loads` instead of `parse_json` | adapters+formats | caught | |
| 6 | 27 | Return the bytes unparsed | adapters+formats | caught | |
| 7 | 31 | `convert` returns `None` | adapters+formats | caught | |
| 8 | 31 | `convert` returns `target(value)` | adapters+formats | caught | |
| 9 | 31 | `convert` returns a copy | adapters+formats | caught | |
| 10 | 35 | Drop the `bytes` pass-through | adapters+formats | caught | |
| 11 | 35 | `bytearray` passes through too | full | survived | It would only accept more. The engine sends `bytes` bodies itself. |
| 12 | 37 | A `str` is returned as raw UTF-8 | full | survived | adapters.dictionary-03 |
| 13 | 38 | Encode as UTF-16 | full | survived | adapters.dictionary-03 |
| 14 | 38 | `ensure_ascii=False` | full | survived | adapters.dictionary-03 |
| 15 | 38 | `default=str` | adapters+formats | caught | |
| 16 | 38 | `skipkeys=True` | full | survived | Nothing in the code suggests adding it. A tuple key is an unlikely body. |
| 17 | 38 | `check_circular=False` | adapters+formats | caught | |
| 18 | 38 | `allow_nan=False` | full | survived | adapters.dictionary-01 |
| 19 | 38 | Compact separators | full | survived | Same JSON, cosmetic. |
| 20 | 39 | Catch `TypeError` only | adapters+formats | caught | |
| 21 | 39 | Catch `ValueError` only | adapters+formats | caught | |
| 22 | 40 | Re-raise the original error | adapters+formats | caught | |
| 23 | 42 | `from None` instead of `from exc` | full | survived | Only the traceback changes. |
| 24 | 41 | Empty error message | full | survived | Wording only. The class is what callers catch. |

## Considered and kept
- `encode` has no `default=` hook, so a `date`, `Enum`, `set`, `Decimal` or dataclass body is refused, while `StdlibAdapter` writes them. The adapter is for SDKs that work in dictionaries, and the refusal is a clear `RequestEncodingError`, not wrong data. No example uses `DictAdapter`.
- `decode` and `convert` ignore `target`. That is the documented purpose (class docstring, `docs/guides/models.md`, `docs/reference.md`).
- `convert` returns text from XML and CSV bodies unchanged. That is "ignores the declared model" again.
- The `bytes` pass-through repeats one in `engine.bodies.encode_body`. It is kept: `ResponseAdapter.encode` is public, every adapter does it, and `test_bytes_are_sent_as_they_are` checks it.
- "Depends on nothing outside the standard library" while importing `endpoint.errors` and `.parsing`: it means no third-party library.

## Unproven
None.
