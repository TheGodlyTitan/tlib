# adapters.pydantic
Verdict: needs work
Verified: 2026-12-23, 4 confirmed, 3 revised, 0 rejected

## adapters.pydantic-01: A union is validated in the order another union was first seen in
- Verdict:   revised -- reproduced on 3.12, 3.14 and pydantic 2.4.2, also for two models with the same fields; rare, so low
- Final severity: low
- Correction: Severity only; the fix as written works (alone: 1604 passed). It needs both orders of one union on one adapter and an input that ties, and no example does that. `typing.List[A | B]` and `List[B | A]` are one cached object, as `Annotated` is, so no key can part them. Cost measured again on 3.14: `list[A]` 3.0 to 6.2 us, `list[A | B | None]` 3.8 to 9.1 us.
- Where:     `PydanticAdapter.adapter_for`, lines 43-53
- Type:      bug
- Severity:  medium
- Problem:   The cache is keyed by the type itself. `A | B == B | A`, also inside `list[...]` and `dict[...]`, but Pydantic breaks ties by order. So the second spelling reuses the first one's `TypeAdapter`. A client with `Card | Token` on one operation and `Token | Card` on another gets the wrong class. Which one is wrong depends on which ran first. There is no error.
- Evidence:  Same output on 3.12 and 3.14 (pydantic 2.14.4). The first line was also reproduced on pydantic 2.4.2.

      from pydantic import BaseModel
      from endpoint import PydanticAdapter
      class A(BaseModel): x: int
      class B(BaseModel):
          x: int
          y: int = 0
      a = PydanticAdapter()
      a.decode(b'{"x":1}', A | B)
      a.decode(b'{"x":1}', B | A)                  # A(x=1); a new adapter gives B(x=1, y=0)
      a.decode(b'[{"x":1}]', list[B | A])          # same effect after list[A | B]
      a.decode(b'{"a":"1"}', dict[str, float | int])  # after dict[str, int | float]: {'a': 1}, not {'a': 1.0}

- Fix:       Key the cache by the type and the order of its arguments:

      from typing import TYPE_CHECKING, get_args

          try:
              key    = member_order(target)
              cached = self.cache.get(key)
          except TypeError:
              return self.type_adapter(target)

          if cached is None:
              cached = self.type_adapter(target)
              self.cache[key] = cached
          return cached

      def member_order(target: Any) -> Any:
          """Return a cache key that keeps the order of a type's arguments.

          ``A | B`` equals ``B | A``, but the two validate differently.
          """
          args = get_args(target)
          if not args:
              return target
          return (target, *map(member_order, args))

- Trade-off:
  - It runs on every decode. Microseconds per `decode` on 3.14, before and after: one model 1.72 to 2.4; `list[A]` 2.16 to 4.0; `list[A | B | None]` 2.54 to 6.0; `Annotated[int, Field(gt=0)]` 1.16 to 2.45. 3.12 is alike. `repr(target)` as the key was tried and rejected: the `Annotated` case cost 13 us.
  - `Callable[[int], str]` is no longer cached, because its arguments hold a list. It is not a response type. Other targets tried (recursive alias, generic model, `tuple[int, ...]`, `Literal`, `Any`, `type[int]`, unhashable `Annotated`) behave as before.
  - Python itself caches `Annotated[...]`, so `Annotated[int | str, F]` and `Annotated[str | int, F]` with the same `F` can still be one object. No library key can change that.
  - Full `tests`: 1603 passed, 1 skipped. ruff, mypy and pyright are clean.
- Test:

      def test_union_order_is_kept():          # Narrow has x; Wide has x and y = 0
          adapter = PydanticAdapter()
          adapter.decode(b'{"x": 1}', Narrow | Wide)
          assert type(adapter.decode(b'{"x": 1}', Wide | Narrow)) is Wide

## adapters.pydantic-02: A Pydantic dataclass is sent without its aliases
- Verdict:   revised -- reproduced on 3.12 and 3.14 and the fix works; no example or doc uses a Pydantic dataclass, and the trade-off misses changes
- Final severity: low
- Correction: Trade-off, also seen old against new: a `SecretStr` field was an encoding error and is now sent as `**********`; `Field(exclude=True)` fields are no longer sent; `computed_field` values are now sent; a stdlib dataclass held in an `Any` field now sends its `None` fields as `null`. The first three match what a `BaseModel` does today. Shared cause with adapters.libraries-01: Pydantic is recognised by `model_dump` or by the module of a base class, and a Pydantic dataclass has neither. This finding owns `dump_model` (and adapters.dumping-E2); adapters.libraries-01 owns the routing. The registry sends aliases only with both (checked together).
- Where:     `PydanticAdapter.dump_model`, lines 108-113
- Type:      bug
- Severity:  medium
- Problem:   Elsewhere entry adapters.dumping-E2; confirmed. A Pydantic dataclass has no `model_dump`, so it goes to `plain_value`, which knows only `metadata["alias"]`. An alias set with `Field(alias=...)` is read on decode and not written on send. The API gets the Python name, with no error. `encode` promises "by alias where one is set". A `field_serializer` on such a class is also ignored. With adapters.libraries-01, `AdapterRegistry` clients reach this too.
- Evidence:  Same output on 3.12 and 3.14.

      @pydantic.dataclasses.dataclass
      class PD: card_name: str = pydantic.Field(alias="cardName")
      a = PydanticAdapter()
      sent = a.encode(a.decode(b'{"cardName":"x"}', PD))   # b'{"card_name": "x"}'
      a.decode(sent, PD)   # ResponseValidationError: cardName Field required

  A stdlib dataclass with `Annotated[str, pydantic.Field(alias="cardName")]` behaves the same way.
- Fix:       After the `model_dump` branch:

      # A Pydantic dataclass, whose aliases only Pydantic knows.
      if "__pydantic_serializer__" in vars(type(value)):
          return self.adapter_for(type(value)).dump_python(
              value, mode="json", by_alias=True, exclude_none=True,
          )

  `vars` leaves a stdlib subclass of a Pydantic dataclass on the old path. The fix does not cover a stdlib dataclass with an `Annotated` alias. Add one line to `docs/guides/models.md`: use a Pydantic dataclass or `metadata={"alias": ...}` to send an alias.
- Trade-off: Pydantic now writes these classes, so output differs from today:
  - `field_serializer` and other Pydantic serializers now apply.
  - `bytes` (UTF-8 only) and `timedelta` fields now work; they raised before. 2.4.2 writes `"PT90S"` and 2.14.4 writes `"PT1M30S"`.
  - A stdlib dataclass with a metadata alias held in an `Any` field is written by its Python name (`{"card": "c"}`, was `{"Card": "c"}`). One held in a field typed as that class keeps the alias.
  - On 2.14.4, `inf` in an `Any` field becomes `null` (was `Infinity`). A typed `float` field is unchanged.
  - On 2.4.2, an `init=False` field is no longer sent.
  - Error message text differs.
  - Encoding 10,000 stdlib dataclasses went from 16-17 ms to 17.5-18 ms (one extra check each). Pydantic dataclasses: 16.5 to 17 ms.
  - Full `tests`: 1603 passed, 1 skipped. ruff and mypy clean. The test below passes on 2.4.2 and 2.14.4.
- Test:

      def test_a_pydantic_dataclass_is_sent_by_alias():
          assert PydanticAdapter().encode(Named(cardName="x")) == b'{"cardName": "x"}'

## adapters.pydantic-03: A type Pydantic cannot build raises a raw Pydantic error
- Verdict:   confirmed -- all three raise raw on 3.12 and 3.14; the fix and test pass, also on pydantic 2.4.2; covers adapters.msgspec-E2
- Final severity: low
- Where:     `decode` lines 67-79 and `convert` lines 86-91
- Type:      contract
- Severity:  low
- Problem:   A plain class, a msgspec struct or an unresolved forward reference as the response type raises `pydantic.errors.*` after the request was sent. `except EndpointError` misses it. `StdlibAdapter` turns the same mistakes into Endpoint errors and names the right adapter.
- Evidence:  On 3.14 and 3.12:

      PydanticAdapter().decode(b'{}', Plain)         # PydanticSchemaGenerationError
      PydanticAdapter().decode(b'{"id":1}', Coin)    # msgspec struct: the same
      PydanticAdapter().decode(b'{}', list["Nope"])  # PydanticUserError; on 2.4.2 PydanticUndefinedAnnotation

- Fix:       In both `decode` and `convert`, import `PydanticUserError` and `PydanticUndefinedAnnotation` from `pydantic`, import `DefinitionError`, and add before `except ValidationError`:

      except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
          raise DefinitionError(
              f"PydanticAdapter cannot build {target!r}: {exc}",
          ) from exc

  `PydanticUndefinedAnnotation` is not a subclass of `PydanticUserError`, so both are needed.
- Trade-off: Code that catches the Pydantic class directly would stop matching; it stays as `__cause__`. A `PydanticUserError` raised inside a user's validator is renamed too. Good inputs are unaffected: only `except` clauses are added. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.
- Test:

      @pytest.mark.parametrize("target", [Plain, list["Nope"]])
      def test_an_unbuildable_type_is_a_definition_error(target):
          with pytest.raises(DefinitionError):
              PydanticAdapter().decode(b"{}", target)
          with pytest.raises(DefinitionError):
              PydanticAdapter().convert({}, target)

## adapters.pydantic-04: Bad text inside a top-level `Json` is reported as a body that is not JSON
- Verdict:   confirmed -- `input` is `str` for the top-level `Json` and `bytes` for a bad body, on 2.4.2 and 2.14.4
- Final severity: low
- Where:     `decode`, lines 70-77
- Type:      bug
- Severity:  low
- Problem:   For the target `pydantic.Json` (or `Json | None`), a valid body such as `"{bad"` raises `ResponseDecodingError`, "response body is not valid JSON". The body is valid JSON. The comment on line 70 says this case should be a validation error, but the inner error has no location here.
- Evidence:  On 2.4.2 and 2.14.4:

      PydanticAdapter().decode(b'"{bad"', pydantic.Json)   # ResponseDecodingError
      # errors()[0]: type json_invalid, loc (), input is a str
      # for a body that really is bad (b'{bad'), input is bytes

- Fix:       Add to the condition:

      error["type"] == "json_invalid" and not error["loc"]
      # A top-level `Json` is unlocated too, but reads text.
      and isinstance(error["input"], bytes)

- Trade-off: Only the class of this one error changes. Invalid, truncated, non-UTF-8, blank and BOM-prefixed bodies all report `input` as bytes on both versions, so they stay decoding errors. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.
- Test:

      def test_bad_text_in_a_top_level_json_is_not_a_bad_body():
          with pytest.raises(ResponseValidationError):
              PydanticAdapter().decode(b'"{bad"', pydantic.Json)

## adapters.pydantic-05: NaN and infinity are sent as invalid JSON
- Verdict:   revised -- reproduced; severity settled for all adapters and the trade-off misses the form path
- Final severity: low
- Correction: Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents. Trade-off to add: `engine.bodies.to_builtins` goes through `encode`, so a form or multipart body holding NaN is refused too (run: today `{"price": NaN}`, after the fix `RequestEncodingError`).
- Decision: Refuse NaN and infinity in every adapter? This breaks a server that accepts the bare words, and costs msgspec encode time (adapters.msgspec-04).
- Where:     `encode`, line 102
- Type:      bug
- Severity:  medium
- Problem:   Elsewhere entry adapters.base-E1; confirmed for this adapter. `encode` writes the bare words `NaN` and `Infinity`, for plain values and for model fields. That is not JSON (RFC 8259, section 6). The protocol says `RequestEncodingError` is raised for what JSON cannot carry.
- Evidence:  On 3.12 and 3.14:

      PydanticAdapter().encode({"a": float("nan")})   # b'{"a": NaN}'
      class F(BaseModel): a: float
      PydanticAdapter().encode(F(a=float("inf")))     # b'{"a": Infinity}'

- Fix:

      return json.dumps(
          value, default=self.dump_model, allow_nan=False,
      ).encode("utf-8")

- Trade-off: A call that sends NaN or infinity now raises, including a NaN dictionary key and a model with `ser_json_inf_nan="constants"`. A server that accepts these words would stop working. `Decimal("NaN")` is still sent as `"NaN"`. It does not reach a value Pydantic already turned into `null` (see 02). No measurable speed change. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.
- Test:

      @pytest.mark.parametrize("value", [math.nan, math.inf])
      def test_a_number_json_lacks_is_refused(value):
          with pytest.raises(RequestEncodingError):
              PydanticAdapter().encode({"a": value})

## adapters.pydantic-06: A very deeply nested request body raises a bare `RecursionError`
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; the fix alone passes. Same cause as adapters.base-E2, adapters.stdlib-02 and adapters.dictionary-02
- Final severity: low
- Where:     `encode`, line 103
- Type:      bug
- Severity:  low
- Problem:   Elsewhere entries adapters.base-E2 and errors.request-E2; confirmed for this adapter, on the request side. Decoding is already covered: a deeply nested response raises `ResponseDecodingError`.
- Evidence:  On 3.12 and 3.14:

      deep = []
      for _ in range(100000): deep = [deep]
      PydanticAdapter().encode(deep)   # RecursionError

- Fix:

      except (TypeError, ValueError, RecursionError) as exc:

- Trade-off: `except RecursionError` around `encode` would stop matching; the original is `__cause__`. Successful calls run the same code. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.
- Test:

      def test_a_body_too_deep_to_write_is_an_encoding_error():
          deep = []
          for _ in range(100000):
              deep = [deep]
          with pytest.raises(RequestEncodingError):
              PydanticAdapter().encode(deep)

## adapters.pydantic-07: No test checks coercion, the error cause, caching or non-model values
- Verdict:   confirmed -- mutants 2, 3, 10, 11, 20, 21 and 23 pass the full `tests` folder and each fails the proposed test
- Final severity: low
- Where:     lines 41-53, 68, 79, 91, 111-113
- Type:      test
- Severity:  low
- Problem:   These promises can break while the suite passes: JSON coercion ("Fully, with coercion"), `__cause__` on validation errors, caching per type, a model written in JSON mode, and a date or dataclass in a body from a `PydanticAdapter` client. The code is correct today.
- Evidence:  Mutations 2, 3, 10, 11, 20, 21 and 23 survived the full `tests` folder.
- Fix:       No source change. Add the test below.
- Trade-off: One more test. It passes on the current code and fails for each of the seven mutants.
- Test:

      class Sent(pydantic.BaseModel):
          at: datetime.date
          raw: bytes = b"ab"

      def test_the_promises_of_the_pydantic_adapter():
          adapter = PydanticAdapter()
          assert adapter.decode(b'"3"', int) == 3
          for call in (lambda: adapter.decode(b'"a"', int),
                       lambda: adapter.convert("a", int)):
              with pytest.raises(ResponseValidationError) as caught:
                  call()
              assert isinstance(caught.value.__cause__, pydantic.ValidationError)
          assert adapter.adapter_for(list[int]) is adapter.adapter_for(list[int])

          @dataclasses.dataclass
          class Box:
              at: datetime.date

          day = datetime.date(2026, 1, 2)
          assert adapter.encode(Sent(at=day)) == b'{"at": "2026-01-02", "raw": "ab"}'
          for value in (Box(day), {"at": day}):
              assert adapter.encode(value) == b'{"at": "2026-01-02"}'

## Elsewhere
None.

## Mutations
Run on a full copy of the snapshot on 3.14. "few" is `test_adapters`, `test_formats`, `test_generics` and `test_references`. A mutant that passed those was then run against the whole `tests` folder ("all"). The unmutated copy passed: 192 (few), 1603 passed and 1 skipped (all).

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 37 | `__init__` raises (setup check) | few | caught | |
| 2 | 52 | Never store in the cache | all | survived | adapters.pydantic-07 |
| 3 | 46 | Never read the cache | all | survived | adapters.pydantic-07 |
| 4 | 47 | No fallback for an unhashable type | few | caught | |
| 5 | 60 | No empty-content check | few | caught | |
| 6 | 62 | No `target is None` branch | few | caught | |
| 7 | 72 | Never raise `ResponseDecodingError` | few | caught | |
| 8 | 72 | Drop the `loc` test | few | caught | |
| 9 | 71 | `any` becomes `all` | all | survived | Equivalent: a body that is not JSON gives exactly one error |
| 10 | 68 | `validate_json` strict | all | survived | adapters.pydantic-07 |
| 11 | 79 | `decode` validation error `from None` | all | survived | adapters.pydantic-07 |
| 12 | 78 | `decode` validation message loses the detail | all | survived | Wording only. The class is tested and the detail stays on `__cause__` |
| 13 | 87 | `validate_python` strict | few | caught | |
| 14 | 88 | `convert` does not wrap errors | few | caught | |
| 15 | 99 | No bytes passthrough | few | caught | |
| 16 | 103 | Catch `TypeError` only | few | caught | |
| 17 | 103 | Catch `ValueError` only | few | caught | |
| 18 | 112 | `by_alias=False` | few | caught | |
| 19 | 112 | `exclude_none=False` | few | caught | |
| 20 | 112 | `mode="python"` | all | survived | adapters.pydantic-07 |
| 21 | 113 | No `plain_value` fallback | all | survived | adapters.pydantic-07 |
| 22 | 37 | No `require_library` | few | caught | |
| 23 | 91 | `convert` validation error `from None` | all | survived | adapters.pydantic-07 |

## Considered and kept
- `exclude_none=True` drops `None` model fields but keeps `None` values in a dict inside a model. So the docstring is right on 2.4.2 and 2.14.4.
- An unhashable target builds a new `TypeAdapter` on every call. It is the only safe choice, and it is rare.
- A `Field(...)` object written inline in each `client.request` call gives a new cache key each time, so the cache grows. Operations evaluate their annotations once. Only repeated inline use would matter, and I found no caller that does it.
- The cache has no lock. A race only builds the same adapter twice.
- `decode` with `target=None` parses with the standard library, as the other adapters do.
- Exceptions other than `ValueError` or `AssertionError` from a user's validator pass through unwrapped. That is Pydantic's documented behaviour for validators.
- `require_library` checks that `pydantic` imports, not its version. The extra pins `>=2.4.2`.
- `bytes` given to `encode` are sent unchanged, as in every adapter.
- `Any` for targets and results is needed: a target can be any type expression.
- adapters.dumping-E2 is adapters.pydantic-02. adapters.base-E1 is 05. adapters.base-E2 and errors.request-E2 are 06. All hold for this adapter.

## Unproven
None.
