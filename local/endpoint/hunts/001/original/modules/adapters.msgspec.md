# adapters.msgspec
Verdict: minor changes
Verified: 2026-12-23, 7 confirmed, 3 revised, 0 rejected

## adapters.msgspec-01: A body that is not UTF-8 raises a bare `UnicodeDecodeError` on msgspec below 0.23
- Verdict:   revised -- reproduced on 0.18.4 and 0.22.0 (3.12); it needs an old msgspec and a server sending bad UTF-8, so low
- Final severity: low
- Correction: Severity only; rare by brief.md's scale. The fix and test hold: the test fails unfixed on 0.18.4, and the combined copy passes on 0.18.4.
- Where:     `MsgspecAdapter.decode`, line 53
- Type:      bug
- Severity:  medium
- Problem:   `ResponseAdapter.decode` says a body that is not JSON raises `ResponseDecodingError`, and the errors guide says every exception derives from `EndpointError`. msgspec 0.18.4 to 0.22.0 raise `UnicodeDecodeError` for a bad byte inside a string. It is a `ValueError`, not a `msgspec.DecodeError`, so it escapes. A server that labels Latin-1 as JSON meets this, for example through the Stripe or FRED example. `pyproject.toml` allows these versions and `docs/compatibility.md` lists two of them as tested. msgspec 0.23.0 does not have the problem.
- Evidence:  A client run on msgspec 0.18.4:

      from __future__ import annotations
      import msgspec
      from endpoint import Client, MsgspecAdapter, EndpointError
      from endpoint.testing import MockTransport, Route

      class Customer(msgspec.Struct):
          id: str

      class Api(Client):
          HOST = "https://api.test"
          ADAPTER = MsgspecAdapter

      t = MockTransport([Route("GET", "/c", 200, b'{"id":"\xff"}', {"Content-Type": "application/json"})])
      try:
          Api(transport=t).request("GET", "/c", Customer)
      except EndpointError as e:
          print("Endpoint:", type(e).__name__)
      except Exception as e:
          print("RAW:", type(e).__name__, e)

  Output: `RAW: UnicodeDecodeError 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte`. `MsgspecAdapter().decode(b'"\xff"', str)` raises `UnicodeDecodeError` on 0.18.4, 0.19.0, 0.20.0, 0.21.0 and 0.22.0, and `ResponseDecodingError` on 0.23.0.
- Fix:

      except (msgspec.DecodeError, UnicodeDecodeError, RecursionError) as exc:

- Trade-off: The only difference is the class raised for such a body on old msgspec. Code that catches `UnicodeDecodeError` or `ValueError` there would miss it. Full `tests`: 1603 passed on msgspec 0.23, 1601 passed and 3 skipped on 0.18.4; ruff and mypy pass. No cost on success.
- Test:      `decode(b'{"page": "\xff"}', dict)` raises `ResponseDecodingError`. It fails today on 0.18.4 and passes with the fix. The oldest-version CI job (`msgspec==0.18.4`) runs it.

## adapters.msgspec-02: A type msgspec cannot build raises a raw `TypeError` or `NameError` after the request
- Verdict:   revised -- reproduced; it is a declaration mistake that fails loudly on the first call, rated low like adapters.pydantic-03
- Final severity: low
- Correction: Severity only. `examples/stripe/client.py` already avoids the union, so no caller meets it.
- Where:     `MsgspecAdapter.decode` lines 47-56 and `convert` lines 62-67
- Type:      bug
- Severity:  medium
- Problem:   msgspec raises `TypeError` for a type it cannot build, such as two untagged structs in a union, and `NameError` for an annotation that names nothing. Both escape as they are, so `except EndpointError` misses them. `StdlibAdapter` raises `DefinitionError` for both cases (`test_an_annotation_that_names_nothing_is_a_definition_error`). The union is a real case: `examples/stripe/client.py` chooses between `Customer` and `Deleted` by hand because msgspec cannot read `Customer | Deleted`. That limit is known; the error class is not.
- Evidence:  The script of adapters.msgspec-01 with these models and bodies, on msgspec 0.18.4 and 0.23.0:

      class Deleted(msgspec.Struct):
          id: str
      class Broken(msgspec.Struct):
          x: "Missing"
      # request("GET", "/c", Customer | Deleted), body b'{"id":"a"}'
      # request("GET", "/c", Broken),             body b'{"x":1}'

  Output:

      RAW: TypeError If a type union contains multiple Struct types, all Struct types must be tagged ...
      RAW: NameError name 'Missing' is not defined

  One request had been sent in each case. `convert({}, A | B)` raises the same `TypeError`. `list[int] | list[str]` and a union of two dataclasses do too.
- Fix:       Import `DefinitionError` from `endpoint.errors`, add a helper, and add the same clause to `decode` (before the `DecodeError` clause) and to `convert`.

      def unbuildable(target: Any, exc: Exception) -> DefinitionError:
          """Return the error for a type msgspec cannot build."""
          return DefinitionError(f"MsgspecAdapter cannot build {target!r}: {exc}")

      except (TypeError, NameError) as exc:
          raise unbuildable(target, exc) from exc

- Trade-off: Code that catches `TypeError` or `NameError` here would miss it. A `NameError` raised inside a model's own `__post_init__` would also be reported as `DefinitionError`. A `TypeError` from `__post_init__` is not affected: msgspec already turns it into `ValidationError` (checked on 0.18.4 and 0.23.0). Full `tests` pass on 0.23 and 0.18.4; ruff and mypy pass. No cost on success.
- Test:      `decode(b"{}", A | B)` and `convert({}, A | B)` raise `DefinitionError`, for two untagged structs. Fails today, passes with the fix.

## adapters.msgspec-03: `convert` lets a `RecursionError` escape
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass. Covers adapters.converter-E1
- Final severity: low
- Where:     `MsgspecAdapter.convert`, line 64
- Type:      bug
- Severity:  low
- Problem:   Elsewhere entry adapters.converter-E1; it is correct. `ModelConverter.convert` promises `ResponseValidationError`, and `StdlibAdapter.convert` turns `RecursionError` into it. This one does not. It needs a direct `convert` call or a user's own codec, because `XMLCodec` refuses deep bodies first.
- Evidence:  On 3.12 and 3.14:

      class Deep(msgspec.Struct):
          child: "Deep|None" = None
      deep = {}
      for _ in range(100000):
          deep = {"child": deep}
      MsgspecAdapter().convert(deep, Deep)   # RecursionError

- Fix:

      except (msgspec.ValidationError, RecursionError) as exc:

  in `convert`.
- Trade-off: Code that catches `RecursionError` there would miss it. Full `tests`, ruff and mypy pass. No cost on success.
- Test:      The script above expects `ResponseValidationError`. Fails today, passes with the fix.

## adapters.msgspec-04: A NaN or infinite float is sent as `null`
- Verdict:   revised -- reproduced and the fix works on every odd input tried; the trade-off misses the form path
- Final severity: low
- Correction: Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents. Trade-off to add: `engine.bodies.to_builtins` goes through `encode`, so a form or multipart body holding NaN is refused too (run: today `{"price": NaN}`, after the fix `RequestEncodingError`). Cost measured again on 3.14: 100 structs holding `None` 5.9 to 59 us.
- Decision: Refuse NaN and infinity in every adapter? This breaks a server that accepts the bare words, and costs msgspec encode time (adapters.msgspec-04).
- Where:     `MsgspecAdapter.encode`, line 77
- Type:      bug
- Severity:  low
- Problem:   Elsewhere entry adapters.base-E1, msgspec part; it is correct. msgspec writes `null` for NaN and infinity, so a computed value is changed with no error. `ResponseAdapter.encode` promises `RequestEncodingError` for something JSON cannot carry. I rate it low: no example client sends computed floats. The combine step should set one policy for all adapters and apply this only if that policy is "refuse".
- Evidence:  On 0.18.4 and 0.23.0, `MsgspecAdapter().encode({'x': float('nan'), 'y': [float('inf')]})` gives `b'{"x":null,"y":[null]}'`.
- Fix:       Add `import json`, and replace the `return` inside the `try`:

      content = bytes(msgspec.json.encode(value))
      if b"null" in content:
          # msgspec writes a NaN or infinite float as null.
          plain = msgspec.to_builtins(
              value, builtin_types=(msgspec.Raw,), str_keys=True,
          )
          json.dumps(plain, allow_nan=False, default=str)
      return content

- Trade-off: A body with NaN or infinity now raises; a caller who relied on `null` breaks. Outputs were unchanged for structs, tagged structs, dataclasses, `Raw`, `Decimal('NaN')`, int, enum, date and NaN keys, bytes-like values and sets. Cost on encode, once per request body: 100 structs holding `None` went from 5.8 to 50.8 us, one such struct from 0.42 to 3.9 us. A body with no `null` costs about the same (11.6 to 12.3 us, 0.48 to 0.76 us). Full `tests`, ruff and mypy pass.
- Test:      `encode({"x": float("nan")})` raises `RequestEncodingError`. Fails today, passes with the fix.

## adapters.msgspec-05: A body with a UTF-8 byte order mark is refused when a type is declared
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass. The pydantic half is adapters.msgspec-E1
- Final severity: low
- Where:     `MsgspecAdapter.decode`, line 48
- Type:      bug
- Severity:  low
- Problem:   `StdlibAdapter` and `DictAdapter` read past a byte order mark. So does this adapter when the target is `None`, because that path uses `parse_json`. With a type it says "response body is not valid JSON". RFC 8259 section 8.1 allows a parser to ignore the mark. Low: no example API is known to send one.
- Evidence:  On 0.18.4 and 0.23.0:

      MsgspecAdapter().decode(b'\xef\xbb\xbf[1]', None)   # [1]
      MsgspecAdapter().decode(b'\xef\xbb\xbf[1]', list)   # ResponseDecodingError: JSON is malformed
      StdlibAdapter().decode(b'\xef\xbb\xbf[1]', list)    # [1]

- Fix:       Add `from codecs import BOM_UTF8`, and before the `try` in `decode`:

      if content[:3] == BOM_UTF8:
          content = content[3:]

- Trade-off: A body that was refused now decodes. `memoryview` and `str` input, which the signature does not allow but which work today, still give the same result. A body that is only the mark is still a decoding error ("Input data was truncated"). About 0.1 us more on a 2.3 us decode, at the edge of the noise. Full `tests`, ruff and mypy pass. `PydanticAdapter` has the same gap: see adapters.msgspec-E1.
- Test:      `decode(b"\xef\xbb\xbf[1]", list[int]) == [1]`. Fails today, passes with the fix.

## adapters.msgspec-06: Nothing checks that JSON decoding is strict
- Verdict:   confirmed -- mutant 7 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `MsgspecAdapter.decode`, line 48
- Type:      test
- Severity:  low
- Problem:   The class docstring and `docs/guides/models.md` say JSON is strict. Passing `strict=False` to the JSON decoder keeps the whole suite green. `test_validating_adapters_reject_a_wrong_scalar` sends a number for a string, which lax mode refuses too.
- Evidence:  Mutation 7: 1603 passed, 1 skipped.
- Fix:       Add a test:

      def test_json_is_strict():
          class Num(msgspec.Struct):
              page: int = 0
          with pytest.raises(ResponseValidationError):
              MsgspecAdapter().decode(b'{"page": "7"}', Num)

- Trade-off: One test; no source change. It passes on the unchanged module and fails on the mutant.
- Test:      The test above.

## adapters.msgspec-07: Nothing checks that `encode` maps a `ValueError`
- Verdict:   confirmed -- mutant 15 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `MsgspecAdapter.encode`, line 78
- Type:      test
- Severity:  low
- Problem:   A lone surrogate makes msgspec raise `UnicodeEncodeError`. Dropping `ValueError` from the clause keeps the suite green, and a direct `encode` or `to_builtins` call would then leak it.
- Evidence:  Mutation 15: 1603 passed, 1 skipped.
- Fix:       Add a test:

      def test_a_lone_surrogate_is_an_encoding_error():
          with pytest.raises(RequestEncodingError):
              MsgspecAdapter().encode("\ud800")

- Trade-off: One test; no source change. It passes on the unchanged module and fails on the mutant.
- Test:      The test above.

## adapters.msgspec-08: The models guide says a dataclass field holding `None` is omitted
- Verdict:   confirmed -- `b'{"a":null}'` from msgspec, `b'{}'` from the other two, against the guide's sentence
- Final severity: low
- Where:     `docs/guides/models.md` lines 25-27, against `MsgspecAdapter.encode` and the class docstring, lines 30-32
- Type:      contract
- Severity:  low
- Problem:   The guide says "a Pydantic or dataclass field holding `None` is omitted". This adapter builds and sends dataclasses too, and writes the field as `null`. A user who moves a client with dataclass bodies to `MsgspecAdapter` sends different requests, and `omit_defaults=True` does not exist for a dataclass. The module's docstring is right; the guide is not.
- Evidence:  For `@dataclass class D: a: int | None = None`: `StdlibAdapter().encode(D())` gives `b'{}'`, `PydanticAdapter` the same, `MsgspecAdapter` gives `b'{"a":null}'`.
- Fix:       In the guide, after that sentence: "`MsgspecAdapter` writes a dataclass as it does a struct, so there the field is sent as `null`."
- Trade-off: Documentation only. Changing the wire form instead would change requests that work today.
- Test:      None needed for the text.

## Elsewhere
### adapters.msgspec-E1: `PydanticAdapter` refuses a byte order mark when a type is declared
- Verdict:   confirmed -- no finding in adapters.pydantic covers it; reproduced on 3.12, 3.14 and pydantic 2.4.2
- Final severity: low
- Correction: Fix, in `adapters/pydantic.py` (alone: 1604 passed, also passes on 2.4.2): add `from codecs import BOM_UTF8`, and in `decode` after the `target is None` branch:

      if content[:3] == BOM_UTF8:
          content = content[3:]

  Test: `PydanticAdapter().decode(b"\xef\xbb\xbf[1]", list[int]) == [1]`, fails today. This also answers the pydantic half of adapters.parsing-E1. UTF-16, in that entry, should stay refused by both: RFC 8259 requires UTF-8.
- Module:    adapters.pydantic
- Severity:  low
- Problem:   Same gap as adapters.msgspec-05. `decode` with a type refuses the body that `decode` with `None`, `StdlibAdapter` and `DictAdapter` accept.
- Evidence:  `PydanticAdapter().decode(b'\xef\xbb\xbf[1]', list)` raises `ResponseDecodingError` ("Invalid JSON: expected value at line 1 column 1"). With target `None` it gives `[1]`. msgspec 0.23 venvs, 3.12 and 3.14.

### adapters.msgspec-E2: `PydanticAdapter` lets `PydanticSchemaGenerationError` escape
- Verdict:   confirmed -- covered by adapters.pydantic-03 (`PydanticSchemaGenerationError` is a `PydanticUserError`)
- Final severity: low
- Owner: adapters.pydantic-03
- Module:    adapters.pydantic
- Severity:  low
- Problem:   For a type Pydantic cannot build, `decode` and `convert` raise Pydantic's own error, so `except EndpointError` misses it. `StdlibAdapter` raises `DefinitionError`.
- Evidence:  With `class C: pass`, `PydanticAdapter().decode(b'{}', C)` and `.convert({}, C)` both raise `pydantic.errors.PydanticSchemaGenerationError`.

## Mutations
Each was applied alone to `adapters/msgspec.py` in a full copy. The whole `tests` folder was run with `-x` on 3.14 and msgspec 0.23. The unmutated copy gave 1603 passed, 1 skipped. A copy with a `raise` in the module failed to load the tests, so the copy is the code under test.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 36 | drop `require_library` | tests | caught | |
| 2 | 40 | empty body not returned as `None` | tests | caught | |
| 3 | 42 | `None` target not handled apart | tests | caught | |
| 4 | 43 | `None` target parsed by msgspec, not `parse_json` | tests | caught | |
| 5 | 49 | decode: `ValidationError` not mapped | tests | caught | |
| 6 | 53 | decode: `DecodeError` not mapped | tests | caught | |
| 7 | 48 | JSON decode with `strict=False` | tests | survived | adapters.msgspec-06 |
| 8 | 53 | decode: `RecursionError` not mapped | tests | caught | |
| 9 | 63 | convert with `strict=True` | tests | caught | |
| 10 | 64 | convert: `ValidationError` not mapped | tests | caught | |
| 11 | 71 | bytes not passed through | tests | caught | |
| 12 | 78 | encode: `TypeError` not mapped | tests | caught | |
| 13 | 78 | encode: `RecursionError` not mapped | tests | caught | |
| 14 | 77 | drop `bytes()` around the encoder | tests | survived | No behaviour change: msgspec already returns `bytes`. |
| 15 | 78 | encode: `ValueError` not mapped | tests | survived | adapters.msgspec-07 |
| 16 | 51 | decode error message replaced by `"x"` | tests | survived | Message wording only; the class is what callers rely on. |
| 17 | 52 | decode error loses its cause (`from None`) | tests | survived | Debugging detail only; no caller reads `__cause__` here. |

## Considered and kept
- `decode` catches `ValidationError` before `DecodeError`: the first is a subclass of the second, so the order is needed.
- `convert` uses `strict=False` and `decode` does not. XML and CSV carry only text. The docstring says so, and mutation 9 is caught.
- `convert` has no `None` target case. `decode_body` returns before calling it when the model is `None`.
- `import msgspec` inside each method: the library is optional, and `__init__` has already checked it.
- A new decoder per call through `msgspec.json.decode`: no measured need for a cached one.
- A UTF-16 or UTF-32 body is refused here and read by `StdlibAdapter`. RFC 8259 requires UTF-8.
- A top-level `bytearray` or `memoryview` body is sent as a base64 string, while the other adapters refuse it. That is msgspec's documented form for binary values, and the same form is used for struct fields.
- A `KeyError` raised by a model's `__post_init__` escapes. It is the model author's code; msgspec already maps `ValueError` and `TypeError`.
- Very large integers encode and decode correctly on 0.18.4 and 0.23.0.
- adapters.base-E2 says this adapter already maps a deep request body to `RequestEncodingError`. Correct, and mutation 13 is caught.

## Unproven
None.
