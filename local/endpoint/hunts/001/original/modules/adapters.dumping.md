# adapters.dumping
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 1 revised, 0 rejected

## adapters.dumping-01: A PydanticAdapter client is told that StdlibAdapter cannot write the value
- Verdict:   confirmed -- message reproduced; fix and test pass
- Final severity: low
- Where:     `plain_value`, line 52
- Type:      contract
- Severity:  low
- Problem:   `PydanticAdapter.dump_model` falls back to `plain_value`. A msgspec struct in a body then fails with "StdlibAdapter cannot write ...", although the client uses `PydanticAdapter`. The reader looks for an adapter they never set. The advice after the semicolon is correct.
- Evidence:  Callers of `plain_value`: `adapters/stdlib.py` and `adapters/pydantic.py`. Script (same output on 3.12 and 3.14):

      import msgspec
      from endpoint import PydanticAdapter
      class Card(msgspec.Struct): name: str
      PydanticAdapter().encode({"c": Card("a")})

      RequestEncodingError: cannot serialise dict as JSON: StdlibAdapter cannot write Card; set ADAPTER = MsgspecAdapter on the client, or AdapterRegistry to mix model libraries

- Fix:       Do not name the adapter:

      raise TypeError(f"this adapter cannot write {advice}")

- Trade-off: Only the message text changes, for `StdlibAdapter`, `PydanticAdapter` and `AdapterRegistry`. No test, example or doc matches the old text (grep for "cannot write" and "set ADAPTER"). Full `tests` with the fix and the test below: 1604 passed, 1 skipped; ruff and mypy clean. `structure.py` keeps its own "StdlibAdapter cannot build", which only `StdlibAdapter` reaches.
- Test:      In `tests/test_adapters.py`. It fails without the fix.

      def test_the_advice_does_not_name_an_adapter_in_use():
          with pytest.raises(RequestEncodingError) as caught:
              PydanticAdapter().encode(msgspec.defstruct("Card", [])())
          assert "StdlibAdapter cannot" not in str(caught.value)

## adapters.dumping-02: No test checks datetime, time or set output, or that a dataclass class is refused
- Verdict:   confirmed -- mutants 5, 8, 10 and 13 pass the full `tests` folder and each fails the proposed tests
- Final severity: low
- Where:     `plain_value` lines 35 and 43-46, `TEMPORAL` line 18, `SETS` line 21
- Type:      test
- Severity:  low
- Problem:   Four breaks pass the whole suite. A datetime could be sent as `2026-01-02 03:04:00` (no `T`). A `time` or a plain `set` could become an encoding error. A dataclass class passed by mistake could be sent as its defaults instead of being refused. The current code is correct in all four.
- Evidence:  Mutations 5, 8, 10 and 13 below survived the full `tests` folder (1603 passed, 1 skipped).
- Fix:       Add the tests below. No source change.
- Trade-off: Four more test cases. Checked: full `tests` 1607 passed, 1 skipped; ruff and mypy clean.
- Test:      In `tests/test_adapters.py`, with `from datetime import date, datetime, time`. Each of the four mutants fails with them.

      @pytest.mark.parametrize("value, sent", [
          (datetime(2026, 1, 2, 3, 4), b'"2026-01-02T03:04:00"'),
          (time(3, 4), b'"03:04:00"'),
          ({1}, b"[1]"),
      ])
      def test_a_value_json_lacks_is_written_in_its_wire_form(value, sent):
          assert StdlibAdapter().encode(value) == sent


      def test_a_dataclass_itself_is_not_written():
          with pytest.raises(RequestEncodingError):
              StdlibAdapter().encode(Crate)

## Elsewhere
### adapters.dumping-E1: AdapterRegistry cannot send a dataclass that holds a Pydantic model or msgspec struct
- Verdict:   confirmed -- both errors reproduced; covered by adapters.libraries-04 (message only)
- Final severity: low
- Owner: adapters.libraries-04
- Module:    adapters.libraries (`value_libraries` and `model_libraries`, used by `adapters.registry`)
- Severity:  low
- Problem:   Neither function looks inside dataclass fields. A dataclass holding a model goes to `StdlibAdapter`, for encoding and decoding. The error then tells the caller to use `AdapterRegistry`, which they already use. The registry docstring says a type naming a Pydantic model "anywhere in it" goes to `PydanticAdapter`. No example does this today.
- Evidence:  Script (same output on 3.12 and 3.14):

      import dataclasses as dc, pydantic
      from endpoint import AdapterRegistry
      class Model(pydantic.BaseModel): name: str
      @dc.dataclass
      class Box: card: object
      AdapterRegistry().encode(Box(Model(name="a")))
      AdapterRegistry().decode(b'{"card":{"name":"a"}}', dc.make_dataclass("B", [("card", Model)]))

      RequestEncodingError: cannot serialise Box as JSON: StdlibAdapter cannot write Model; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries
      DefinitionError: StdlibAdapter cannot build Model; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries

### adapters.dumping-E2: PydanticAdapter drops pydantic aliases when it sends a dataclass
- Verdict:   revised -- covered by adapters.pydantic-02; medium has no caller, so low
- Final severity: low
- Owner: adapters.pydantic-02
- Module:    adapters.pydantic (`PydanticAdapter.dump_model`)
- Severity:  medium
- Problem:   A dataclass has no `model_dump`, so `dump_model` hands it to `plain_value`, which knows only `metadata["alias"]`. An alias set with `pydantic.Field(alias=...)` is read when decoding but not when sending. The API gets the Python name and the caller sees no error. `encode` promises "by alias where one is set". This holds for a `pydantic.dataclasses` dataclass and for a stdlib dataclass with `Annotated[str, pydantic.Field(alias=...)]`.
- Evidence:  Script (same output on 3.12 and 3.14, pydantic 2.14):

      import pydantic, pydantic.dataclasses
      from endpoint import PydanticAdapter
      @pydantic.dataclasses.dataclass
      class PD: card_name: str = pydantic.Field(alias="cardName")
      a = PydanticAdapter()
      sent = a.encode(a.decode(b'{"cardName":"x"}', PD)); print(sent)
      a.decode(sent, PD)

      b'{"card_name": "x"}'
      ResponseValidationError: ... 1 validation error for PD  cardName  Field required

## Mutations
"Tests run": `test_adapters` is `tests/test_adapters.py`. "All" means it passed there and the whole `tests` folder was then run. The unmutated copy passed (1603 passed, 1 skipped).

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 25 | Body raises `RuntimeError` (setup check) | test_adapters | caught | |
| 2 | 39 | Keep `None` fields | All | caught | |
| 3 | 39 | Drop every falsy field | All | caught | |
| 4 | 37 | Python name instead of wire name | All | caught | |
| 5 | 35 | No `not isinstance(value, type)` guard | All | survived | adapters.dumping-02 |
| 6 | 41 | No `Enum` branch | test_adapters | caught | |
| 7 | 42 | Enum writes its name | test_adapters | caught | |
| 8 | 18 | `TEMPORAL = (date,)` | All | survived | adapters.dumping-02 |
| 9 | 18 | `TEMPORAL = (time,)` | test_adapters | caught | |
| 10 | 44 | `str(value)` instead of `isoformat()` | All | survived | adapters.dumping-02 |
| 11 | 45 | No set branch | test_adapters | caught | |
| 12 | 21 | `SETS = (set,)` | test_adapters | caught | |
| 13 | 21 | `SETS = (frozenset,)` | All | survived | adapters.dumping-02 |
| 14 | 47 | No `PARSED` branch | test_adapters | caught | |
| 15 | 51 | Never give advice | All | caught | |
| 16 | 52 | Advice message replaced | All | caught | |
| 17 | 53 | "not JSON serialisable" message replaced | All | survived | Wording only. The error class is tested, and no caller can depend on the text |
| 18 | 53 | Return `None` for an unknown type | test_adapters | caught | |
| 19 | 53 | Return `str(value)` for an unknown type | test_adapters | caught | |

## Considered and kept
- The rewrite in e69ba45 does not change behaviour. The old and new functions gave the same result or the same error on 19 inputs: empty and nested dataclasses, a dataclass class, aliases, enums and flags, date, datetime, time, sets, UUID, NaN Decimal, bytes, unknown objects, both model libraries and an unset `init=False` field. Removing `datetime` from the tuple is safe, as it is a subclass of `date`.
- `Decimal` and `UUID` are written as JSON strings. `StdlibAdapter` reads them back from strings through the same `PARSED` tuple.
- Importing `PARSED` from `structure` keeps one list for both directions.
- `None` is left out only for dataclass fields, not for dict entries. `docs/guides/models.md` and a test say so.
- A dataclass field with `init=False` is sent although decoding does not read it. It is part of the object the caller built.
- Mappings that are not `dict`, and iterables such as `range` or a deque, are refused with a clear `RequestEncodingError`. This is what `json` does, and I found no caller that sends one.
- An `init=False` field that was never set raises a raw `AttributeError`. The object is broken, and the error names the attribute.
- `elsewhere.md` has no entry for this module.

## Unproven
None.
