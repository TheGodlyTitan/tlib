# adapters.libraries
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 2 revised, 0 rejected

## adapters.libraries-01: AdapterRegistry sends a Pydantic dataclass to StdlibAdapter, which silently drops aliased values
- Verdict:   revised -- reproduced on 3.12 and 3.14 and the fix works, also on pydantic 2.4.2; no example uses a Pydantic dataclass, so low
- Final severity: low
- Correction: Severity only by brief.md's caller rule; it would be medium if Pydantic dataclasses count as ordinary use, since a default silently replaces the sent value. Trade-off with adapters.registry-02 applied too: a body mixing a Pydantic dataclass and a msgspec struct, which is sent today, raises `RequestEncodingError`, not `DefinitionError`. Encoding by alias also needs adapters.pydantic-02.
- Where:     `model_libraries`, lines 76-81
- Type:      bug
- Severity:  medium
- Problem:   A `pydantic.dataclasses.dataclass` has a user module in its MRO, not `pydantic`. So the registry picks `StdlibAdapter`. That adapter does not know `Field(alias=...)`. A required aliased field fails with an error that blames the response. An aliased field with a default is filled with the default, with no error. This hits anyone who uses `AdapterRegistry` with Pydantic dataclasses. No example client does this today.
- Evidence:  Script, same output on 3.12 and 3.14:

      import pydantic, pydantic.dataclasses
      from endpoint import AdapterRegistry, PydanticAdapter
      @pydantic.dataclasses.dataclass
      class Card: card_name: str = pydantic.Field("unnamed", alias="cardName")
      for a in (AdapterRegistry(), PydanticAdapter()):
          print(type(a).__name__, a.decode(b'{"cardName":"Pikachu"}', Card))

      AdapterRegistry Card(card_name='unnamed')
      PydanticAdapter Card(card_name='Pikachu')

- Fix:       In `model_libraries`, after `found` is built. It still imports nothing. `__pydantic_validator__` is present on a Pydantic dataclass at the floor, 2.4.2, and absent on a stdlib dataclass (checked by installing 2.4.2).

      if hasattr(target, "__pydantic_validator__"):
          found.add("pydantic")

  Tested alone: full tests (2036 passed, 1 skipped), ruff, mypy and pyright pass.
- Trade-off: A Pydantic dataclass now goes to `PydanticAdapter`, so its own config applies.
  - `extra="forbid"` now rejects extra keys. Before, they were dropped.
  - A Pydantic dataclass together with a msgspec struct, in one type (`PD | Struct`) or one body (`[PD(), Struct()]`), now raises `DefinitionError`. Before, `MsgspecAdapter` took it.
  - A subclass made with the stdlib `@dataclass` is routed to Pydantic too.
  - Validation error text changes.
  - Encoded bytes are the same for a plain Pydantic dataclass: both adapters use `plain_value`. Aliases are still not written; that is adapters.dumping-E2.
  - Speed: `model_libraries(list[int])` went from 3.9 us to 4.1-4.7 us. Encoding 10,000 rows took 82-94 ms against 83 ms before, which is mostly run-to-run noise.
- Test:

      @pydantic.dataclasses.dataclass
      class Al: card_name: str = pydantic.Field(alias="cardName")

      def test_a_pydantic_dataclass_is_built_by_pydantic():
          assert AdapterRegistry().decode(b'{"cardName":"x"}', Al).card_name == "x"

  It fails on the current code and passes with the fix.

## adapters.libraries-02: AdapterRegistry.encode raises a bare RecursionError for a circular or deeply nested body
- Verdict:   confirmed -- reproduced; with the fix circular bodies give `RequestEncodingError` and 498 and 2,000 levels are written; 100,000 still fails in `json` (adapters.base-E2)
- Final severity: low
- Where:     `value_libraries`, lines 84-92
- Type:      bug
- Severity:  low
- Problem:   `value_libraries` recurses with no guard, before any adapter runs. A circular body raises `RecursionError`, not `RequestEncodingError`. A body nested 498 deep also fails (3.12 and 3.14), though `StdlibAdapter` alone writes 2,000 levels. Callers who catch Endpoint errors miss it.
- Evidence:  Output on 3.12 and 3.14. `c = []; c.append(c)`; `deep` is a list nested 2,000 deep.

      StdlibAdapter().encode(c)       RequestEncodingError: ... Circular reference detected
      PydanticAdapter().encode(c)     RequestEncodingError: ... Circular reference detected
      AdapterRegistry().encode(c)     RecursionError: maximum recursion depth exceeded
      StdlibAdapter().encode(deep)    4001 bytes
      AdapterRegistry().encode(deep)  RecursionError: maximum recursion depth exceeded

  `tests/test_adapters.py::test_a_value_holding_itself_is_an_encoding_error` lists four adapters and leaves out `AdapterRegistry`.
- Fix:       Walk with a list instead of recursion. `seen` keeps each container alive, so an `id` cannot be reused.

      def value_libraries(value: Any) -> frozenset[str]:
          """Return which of `MODEL_LIBRARIES` a value's own models come from."""
          found: set[str]       = set()
          seen:  dict[int, Any] = {}
          pending               = [value]
          while pending:
              item = pending.pop()
              if not isinstance(item, (dict, list, tuple, set, frozenset)):
                  found |= model_libraries(type(item))
              elif id(item) not in seen:
                  seen[id(item)] = item
                  pending += item.values() if isinstance(item, dict) else item
          return frozenset(found)

  Tested alone: full tests, ruff, mypy and pyright pass.
- Trade-off: Compared old and new on a shared (not circular) list, mixed libraries, tuple with set, a `dict` subclass with its own `values()`, `deque` and an empty dict: same results. A container that appears twice is now walked once. A body about 22,000 deep still raises a bare `RecursionError`, now from `json` in `StdlibAdapter` (adapters.base-E2). Speed: 10,000 rows 78 ms to 71 ms; a small body 8.1 us to 7.8 us.
- Test:      Add `AdapterRegistry` to the parameters of `test_a_value_holding_itself_is_an_encoding_error`.

## adapters.libraries-03: Choosing the library for a body costs ten times as much as writing it
- Verdict:   revised -- the cost is real; a smaller fix gets the same gain for dictionary bodies without a cache
- Final severity: low
- Correction: Instead of `lru_cache`, skip the plain leaves. No kept classes and no hashability trade-off; full `tests` pass. On 3.14, 10,000 rows: registry encode about 120 ms today, 49 ms with the cache, 46 ms with this. It does not speed up a long list of model instances, which the cache would. With adapters.libraries-02 applied:

      PLAIN = frozenset({str, int, float, bool, type(None)})

      if not isinstance(item, (dict, list, tuple, set, frozenset)):
          if type(item) not in PLAIN:
              found |= model_libraries(type(item))
- Where:     `value_libraries`, lines 91-92; `model_libraries`, lines 72-81
- Type:      performance
- Severity:  low
- Problem:   Every leaf value in a body is classified again: MRO walk, `get_args`, set intersection and union. This runs on every `AdapterRegistry.encode`. It matters only for large bodies.
- Evidence:  `timeit`, best of 5, Python 3.14 (3.12 gives similar times). Body `{"rows": [{"id": i, "name": "x", "ok": True, "score": 1.5} for i in range(10_000)]}`; small body `{"name": "x", "qty": 2, "tags": ["a", "b"]}`.

      small     value_libraries 8.4 us;      stdlib encode 3.3 us;    registry encode 13.0 us
      10k rows  value_libraries 77591.8 us;  stdlib encode 7900.1 us; registry encode 84090.0 us

- Fix:       Work each class out once.

      from functools import lru_cache

      @lru_cache(maxsize=256)
      def class_libraries(kind: type) -> frozenset[str]:
          """Return `model_libraries` of a value's class, worked out once."""
          return model_libraries(kind)

  and in `value_libraries`:

      kind: type = type(value)
      return class_libraries(kind)

  The local is needed: mypy rejects `class_libraries(type(value))` on an `Any` value as not `Hashable`. Tested alone: full tests, ruff, mypy and pyright pass. It does not depend on 02. If 02 is applied, the call is `found |= class_libraries(type(item))`.
- Trade-off: After the fix: 10k rows `value_libraries` 23 ms (from 78), registry encode 31 ms (from 84); small body 2.9 us (from 8.1). The cache keeps up to 256 classes alive. A class whose metaclass defines `__eq__` without `__hash__` would raise `TypeError`; today it works. No such class is in the code or examples. No public name changes.
- Test:      No behaviour changes, so the existing registry tests cover it. Recheck with the timing above.

## adapters.libraries-04: The advice tells a registry user to use the registry
- Verdict:   confirmed -- both messages reproduced; fix and test pass, also beside adapters.dumping-01. Covers adapters.dumping-E1
- Final severity: low
- Where:     `adapter_advice`, lines 52-55
- Type:      contract
- Severity:  low
- Problem:   From adapters.dumping-E1. A dataclass holding a Pydantic model or msgspec struct goes to `StdlibAdapter`, because neither `model_libraries` nor `value_libraries` reads dataclass fields. The error then says to use `AdapterRegistry`, which the caller already uses. It does not say why that did not help.
- Evidence:  `M` is a Pydantic model; `Box` is a dataclass with `card: object`; `B` is a dataclass with `card: M`.

      AdapterRegistry().encode(Box(M(name="a")))
        RequestEncodingError: cannot serialise Box as JSON: StdlibAdapter cannot write M; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries
      AdapterRegistry().decode(b'{"card":{"name":"a"}}', B)
        DefinitionError: StdlibAdapter cannot build M; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries

- Fix:       Say the limit in the message.

      f"AdapterRegistry to mix model libraries, which does not look "
      f"inside a dataclass"

  Tested alone: full tests, ruff and mypy pass. Reading the fields instead was considered and not proposed. It needs resolved hints on every call, and it would move a whole dataclass from `StdlibAdapter` to another library. That changes dataclasses that work today, such as `card: M | None` receiving `null`.
- Trade-off: Only the message text changes. The one test that matches it looks for `ADAPTER = <name>`, which stays. It is also shown to users of a single adapter, where the extra words are harmless. No speed effect: it runs only on failure.
- Test:      `pytest.raises(..., match="inside a dataclass")` on the two calls above.

## adapters.libraries-05: No test sends a `type` alias of a model to the registry
- Verdict:   confirmed -- mutant 13 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `model_libraries`, line 73
- Type:      test
- Severity:  low
- Problem:   Without `open_alias`, `type Card = SomeStruct` goes to `StdlibAdapter` and fails. No test notices.
- Evidence:  Mutation 13: the full suite passes with `target = alias`.
- Fix:       Add to `tests/test_formats.py`:

      type CardAlias = StructRef

      def test_an_alias_of_a_model_goes_to_its_library():
          assert isinstance(AdapterRegistry().adapter_for(CardAlias), MsgspecAdapter)

- Trade-off: None for the library: a test only. Run against the unchanged module (passes) and mutation 13 (fails).
- Test:      The test above.

## adapters.libraries-06: Models in a dict, tuple, set, or after the first item are not tested with the registry
- Verdict:   confirmed -- mutants 19, 20, 22, 23 and 24 pass the full `tests` folder and each fails the proposed test
- Final severity: low
- Where:     `value_libraries`, lines 86-92
- Type:      test
- Severity:  low
- Problem:   The registry's choice for a body is only tested with a model on its own or first in a list. Dropping the dict, tuple or set handling, or reading only the first item, passes every test. Each would make a normal request body fail.
- Evidence:  Mutations 19, 20, 22, 23 and 24 survive the full suite.
- Fix:       Add to `tests/test_formats.py`:

      class FrozenRef(msgspec.Struct, frozen=True):
          name: str

      @pytest.mark.parametrize("value", [
          {"a": FrozenRef("x")}, (FrozenRef("x"),), {FrozenRef("x")},
          frozenset({FrozenRef("x")}), [1, FrozenRef("x")],
      ])
      def test_a_model_is_found_in_any_container(value):
          assert b'"name":"x"' in AdapterRegistry().encode(value)

- Trade-off: None for the library: a test only. The same cases were run against the unchanged module (pass) and each of the five mutations (fail).
- Test:      The test above.

## Elsewhere
None.

## Mutations
The unmutated copy passed: 2036 passed, 1 skipped. Caught mutations were run with `-x` on `test_adapters.py`, `test_formats.py`, `test_generics.py` and `examples/pokemon/tests` ("4 files"). Survivors were then run on the full suite. All mutants imported.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 21 | Advise `Pydantic` instead of `PydanticAdapter` | 4 files | caught | |
| 2 | 22 | Remove the msgspec entry | 4 files | caught | |
| 3 | 40 | `except ImportError` to `ModuleNotFoundError` | full | survived | Differs only for an installed but broken library. Not worth a test |
| 4 | 40 | `except ImportError` to `LookupError` | 4 files | caught | |
| 5 | 43 | Message drops `endpoint[...]` | 4 files | caught | |
| 6 | 44 | `from exc` to `from None` | 4 files | caught | |
| 7 | 49 | Look at the class only, not its MRO | 4 files | caught | |
| 8 | 50 | Match the whole module name in `adapter_advice` | 4 files | caught | |
| 9 | 54 | Drop the `AdapterRegistry` half of the advice | full | survived | Wording only; see 04 for its test |
| 10 | 56 | Return the class name instead of `None` | 4 files | caught | |
| 11 | 70 | Remove the recursion guard | 4 files | caught | |
| 12 | 75 | Never add to `opened` | 4 files | caught | |
| 13 | 73 | Do not open aliases | full | survived | 05 |
| 14 | 77 | Match the whole module name in `model_libraries` | 4 files | caught | |
| 15 | 78 | Look at the type only, not its MRO | 4 files | caught | |
| 16 | 80 | Ignore type arguments | 4 files | caught | |
| 17 | 81 | No filter to `MODEL_LIBRARIES` | 4 files | caught | |
| 18 | 81 | Ignore the type's own library | 4 files | caught | |
| 19 | 87 | Read dict keys, not values | full | survived | 06 |
| 20 | 86 | Remove the dict branch | full | survived | 06 |
| 21 | 88 | Drop `list` | 4 files | caught | |
| 22 | 88 | Drop `tuple` | full | survived | 06 |
| 23 | 88 | Drop `set` and `frozenset` | full | survived | 06 |
| 24 | 92 | Read the first item only | full | survived | 06 |
| 25 | 91 | A leaf value names no library | 4 files | caught | |

## Considered and kept
- adapters.dumping-E1 is real and is handled by 04, as a message fix. The registry docstring says "A type naming a Pydantic model anywhere in it". That is about the declared type, and `model_libraries` says it reads ancestry and type arguments only.
- `require_library` catches `ImportError` and says "not installed", even for a broken install. The cause is chained, so the real error is visible.
- `value_libraries` ignores dict keys. A model is not a usable JSON key.
- Other containers, such as `deque` or a non-`dict` `Mapping`, are not walked. `StdlibAdapter` cannot write them either, so they fail with `RequestEncodingError`.
- `model_libraries` is not cached on the decode path: 3.9 us per response is nothing beside a network call.
- `OWNING_ADAPTERS` and `MODEL_LIBRARIES` are in `__all__` but only used here. They are two views of one table; removing names is taste.
- A client on plain `StdlibAdapter` also ignores Pydantic aliases on a Pydantic dataclass. `docs/guides/models.md` says `StdlibAdapter` reads only `metadata={"alias": ...}`, so this is not reported. 01 is about the registry, which promises to pick the right library.

## Unproven
None.
