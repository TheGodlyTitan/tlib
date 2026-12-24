# adapters.parsing
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## adapters.parsing-01: A long `Decimal` sent as a JSON number is rounded, and no page says so
- Verdict:   confirmed -- reproduced on 3.12 and 3.14 (`19.99` is exact, long numbers are rounded); the guide line passes the full tests. Covers adapters.structure-E2
- Final severity: low
- Decision: Document the rounding, or make the default adapter read exact decimals (a design change, not tried)?
- Where:     `parse_json`, line 25; `docs/guides/models.md`, "Choosing an adapter"
- Type:      contract
- Severity:  low
- Problem:   From adapters.structure-E2. `json.loads` reads a number with a fraction as a `float`. A field declared `Decimal` then gets a rounded value with no error. `StdlibAdapter` (the default) and `PydanticAdapter` do this. `MsgspecAdapter` keeps every digit. Numbers of up to 15 digits keep their value, but `1.10` becomes `Decimal('1.1')`. Numbers sent as text are exact. No example client declares a `Decimal`.
- Evidence:  Python 3.14 with `PYTHONPATH=snapshot/src`:

  ```python
  from dataclasses import dataclass
  from decimal import Decimal
  from endpoint import StdlibAdapter, PydanticAdapter, MsgspecAdapter
  @dataclass
  class P:
      price: Decimal
  for a in (StdlibAdapter, PydanticAdapter, MsgspecAdapter):
      print(a.__name__, a().decode(b'{"price": 12345678901234567.89}', P))
  ```

  ```
  StdlibAdapter P(price=Decimal('12345678901234568'))
  PydanticAdapter P(price=Decimal('12345678901234568'))
  MsgspecAdapter P(price=Decimal('12345678901234567.89'))
  ```
- Fix:       Say it in the guide, after "other adapters convert them to the declared scalar." Do not change the parser. `parse_float=Decimal` would put `Decimal` values in `float` fields and in the dictionaries `DictAdapter` returns.

  ```markdown
  A JSON number with a fraction is read as a `float` first, so `StdlibAdapter`
  and `PydanticAdapter` may round a `Decimal` of more than 15 digits, with no
  error. To keep every digit, have it sent as text or use `MsgspecAdapter`.
  ```
- Trade-off: No code or public API change. With only this edit, the full `tests` folder (1603 passed, 1 skipped), ruff and mypy pass. The rounding stays. If the owner wants exact decimals from the default adapter, that is a design change that was not tried here.
- Test:      None for a docs line. `tests/test_docs.py` still passes.

## adapters.parsing-02: No test checks which encodings are read, which are refused, or that numbers stay floats
- Verdict:   confirmed -- mutants 3, 6 and 7 pass the full `tests` folder and each fails the proposed tests, which pass unchanged on 3.12 and 3.14
- Final severity: low
- Where:     `parse_json`, lines 24 to 26
- Type:      test
- Severity:  low
- Problem:   Three changes to the parser pass the whole suite. Catching only `JSONDecodeError` lets a raw `UnicodeDecodeError` escape for a Latin-1 body. Decoding as strict UTF-8 stops a body with a byte order mark, or in UTF-16, being read. `parse_float=Decimal` changes the type of every number with a fraction.
- Evidence:  Mutations 3, 6 and 7 below survive the full `tests` folder.
- Fix:       Add to `tests/test_adapters.py` (merge the imports with those already there):

  ```python
  import pytest

  from endpoint import ResponseDecodingError, DictAdapter


  @pytest.mark.parametrize("body", [b"\xef\xbb\xbf[1.5]", "[1.5]".encode("utf-16")])
  def test_json_in_a_unicode_encoding_is_read(body):
      value = DictAdapter().decode(body, None)
      assert value == [1.5] and type(value[0]) is float


  def test_json_in_another_charset_is_a_decoding_error():
      with pytest.raises(ResponseDecodingError):
          DictAdapter().decode(b'"\xe9"', None)
  ```
- Trade-off: Tests only. They fix today's lenient reading of BOM and UTF-16 as intended. Run as a separate file on the unchanged module: 3 passed. Each of the three mutants fails at least one of them.
- Test:      These are the tests.

## Elsewhere
### adapters.parsing-E1: With a response model, Pydantic and msgspec refuse a body that has a byte order mark
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; the byte order mark is covered by adapters.msgspec-05 and adapters.msgspec-E1. Neither reads UTF-16 with a model, which is rarer still
- Final severity: low
- Owner: adapters.msgspec-05 (msgspec), adapters.msgspec-E1 (Pydantic)
- Module:    adapters.pydantic (`adapters.msgspec` behaves alike)
- Severity:  low
- Problem:   `parse_json` and `Response.json` read UTF-8 with a byte order mark, and UTF-16. So `StdlibAdapter`, `DictAdapter`, and the Pydantic and msgspec adapters with no model all read it. `PydanticAdapter.decode` and `MsgspecAdapter.decode` with a model raise `ResponseDecodingError` ("not valid JSON"). The same body works or fails by the adapter chosen. No API used by an example is known to send one.
- Evidence:  Same result on 3.12 and 3.14:

  ```python
  from dataclasses import dataclass
  from endpoint import StdlibAdapter, PydanticAdapter, MsgspecAdapter
  @dataclass
  class A:
      a: float
  for body in (b'\xef\xbb\xbf{"a":1}', '{"a":1}'.encode("utf-16")):
      for adapter in (StdlibAdapter, PydanticAdapter, MsgspecAdapter):
          try:
              print(adapter.__name__, adapter().decode(body, A))
          except Exception as e:
              print(adapter.__name__, type(e).__name__, str(e)[:110])
  ```

  Output, shortened, the same for both bodies:

  ```
  StdlibAdapter A(a=1)
  PydanticAdapter ResponseDecodingError ... Invalid JSON: expected value at line 1 column 1
  MsgspecAdapter ResponseDecodingError ... JSON is malformed: invalid character (byte 0)
  ```

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | 25 | Setup proof: `return 1` | all of `tests` | caught | The copy is the code under test. The unmutated copy passes |
| 1 | 26 | Do not catch `RecursionError` | all of `tests` | caught | |
| 2 | 26 | Do not catch `ValueError` | all of `tests` | caught | |
| 3 | 26 | Catch `json.JSONDecodeError` in place of `ValueError` | all of `tests` | survived | adapters.parsing-02 |
| 4 | 28 | Drop `{exc}` from the message | all of `tests` | survived | Wording only. The cause is still chained |
| 5 | 29 | Drop `from exc` | all of `tests` | survived | Python still keeps the original as `__context__`, so a traceback shows it |
| 6 | 25 | `json.loads(content.decode('utf-8'))` | all of `tests` | survived | adapters.parsing-02 |
| 7 | 25 | Add `parse_float=Decimal` | all of `tests` | survived | adapters.parsing-02 |
| 8 | 25 | Refuse `NaN` and `Infinity` (`parse_constant=int`) | all of `tests` | survived | Accepting them is not promised either way. See Considered and kept |
| 9 | 25 | Return `None` for empty content | all of `tests` | survived | All four callers return before calling with empty content |
| 10 | 27-29 | Return `None` on failure | all of `tests` | caught | |
| 11 | 26 | Catch nothing (`except ()`) | all of `tests` | caught | |
| 12 | 28 | Change the message prefix | all of `tests` | survived | Wording only |

## Considered and kept
- **`NaN` and `Infinity` are accepted**, although the docstring says "If it is not JSON". This is what `json.loads` does, and `Response.json` and `PydanticAdapter` accept them too. Refusing them would turn responses that work today into errors. `MsgspecAdapter` with a model refuses them.
- **`Response.json` in `messages/response.py` repeats the same `try`.** It cannot import from `adapters`, which is a higher layer (`tests/test_layers.py`). It also returns `None` for an empty body, and `parse_json` does not. Sharing about five lines would need a new module in `messages`. The two behave the same today on every body tried except the empty one.
- **The declared charset is ignored.** JSON between systems must be UTF-8 (RFC 8259, section 8.1). A Latin-1 body raises `ResponseDecodingError`, not a wrong value.
- **A lone surrogate is let through** (`"\ud800"` as raw bytes). `json.loads` does the same for the escaped form, which is valid JSON text.
- **An integer of more than 4300 digits** raises `ResponseDecodingError` through `ValueError`. This is Python's own limit, and the message names it.

## Unproven
None.
