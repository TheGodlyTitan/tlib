# adapters.registry
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 0 revised, 0 rejected

## adapters.registry-01: An adapter with no `convert()` raises the wrong error class in the registry
- Verdict:   confirmed -- both classes reproduced; the fix passes with the changed test
- Final severity: low
- Decision: An existing test asserts `DefinitionError` here. Should this raise `ConfigurationError`, as the engine does for the same fault?
- Where:     `AdapterRegistry.convert`, lines 99-103
- Type:      contract
- Severity:  low
- Problem:   From errors.configuration-E1. The same fault raises two classes. A JSON-only adapter given as `adapter=` raises `ConfigurationError` (`engine/responses.py` 150-154). Registered in a registry, it raises `DefinitionError`, which `docs/guides/errors.md` defines as "A declaration is wrong". The declaration is fine here; the client's adapter cannot serve it. A caller who catches `ConfigurationError` misses the registry case. The history gives no reason for the difference.
- Evidence:  Same output on Python 3.12 and 3.14:

      from endpoint import AdapterRegistry, Client
      from endpoint.messages import Response
      from endpoint.testing import MockTransport
      class JsonOnly:
          def decode(self, content, target): return 1
          def encode(self, value): return b"1"
      def csv(adapter):
          wire = MockTransport(fallback=lambda q: Response(200, {"content-type": "text/csv"}, b"a\n1\n"))
          try: Client(host="https://x.test", transport=wire, adapter=adapter).request("GET", "/x", complex)
          except Exception as e: print(type(e).__name__, "-", e)
      reg = AdapterRegistry(); reg.register(lambda kind: True, JsonOnly())
      csv(JsonOnly()); csv(reg)

      ConfigurationError - JsonOnly has no convert(), so it cannot build a model from a text/csv body
      DefinitionError - JsonOnly has no convert(), so it cannot build <class 'complex'> from a body that is not JSON

- Fix:       Raise `ConfigurationError`, and expect it in `tests/test_adapters.py` line 229 (that file already imports it).

      from endpoint.errors import (
          ConfigurationError,
          DefinitionError,
      )
      ...
          raise ConfigurationError(
              f"{type(adapter).__name__} has no convert(), so it cannot "
              f"build {target!r} from a body that is not JSON",
          )

  Tested alone: full `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), ruff, mypy and pyright pass.
- Trade-off: Code that catches `DefinitionError` for this case stops catching it. Both classes derive from `EndpointError`. The message is unchanged. Compared mixed, empty, bytes, `None`, set, tuple and dataclass bodies and a mixed decode: only this error's class differs.
- Test:      `tests/test_adapters.py::test_a_registered_adapter_serves_only_the_types_it_matches` with `pytest.raises(ConfigurationError, ...)`. It fails on the current code.

## adapters.registry-02: A body that mixes libraries raises `DefinitionError` naming `<class 'list'>`
- Verdict:   confirmed -- reproduced; `RequestEncodingError` is what `encode` documents, and the fix and test pass
- Final severity: low
- Where:     `AdapterRegistry.encode`, line 112 (message from `pick_adapter`, lines 76-81)
- Type:      contract
- Severity:  low
- Problem:   A request body holding both a Pydantic model and a msgspec struct fails with `DefinitionError: <class 'list'> mixes msgspec and pydantic models; one type can be built by one library`. No declaration is wrong: the value passed to this call is. `ResponseAdapter.encode` promises `RequestEncodingError` when a value cannot be written, so `except RequestError` misses it. The message names the container class and talks about building a type, during a send. `pick_adapter` was written for declared types and `encode` reuses it.
- Evidence:  Same output on 3.12 and 3.14:

      import msgspec, pydantic
      from endpoint import AdapterRegistry, Client
      from endpoint.messages import Response
      from endpoint.testing import MockTransport
      class Card(pydantic.BaseModel): id: int
      class Coin(msgspec.Struct): id: int
      wire = MockTransport(fallback=lambda q: Response(204, {}, b""))
      api = Client(host="https://x.test", transport=wire, adapter=AdapterRegistry())
      api.request("POST", "/x", None, body=[Card(id=1), Coin(1)])

      DefinitionError: <class 'list'> mixes msgspec and pydantic models; one type can be built by one library

- Fix:       Check in `encode`, before `pick_adapter`.

      from endpoint.errors import (
          RequestEncodingError,
          DefinitionError,
      )
      ...
          found = value_libraries(value)
          if len(found) > 1:
              listed = " and ".join(sorted(found))
              raise RequestEncodingError(
                  f"cannot serialise {kind.__name__} as JSON: it mixes {listed} "
                  f"models, and one body is written by one library",
              )
          return self.pick_adapter(found, kind).encode(value)

  Tested alone: full `tests` folder on 3.14 and 3.12, ruff, mypy and pyright pass.
- Trade-off: Code that catches `DefinitionError` around a send stops catching this. Compared old and new on mixed list and dict, empty list, bytes, `None`, Pydantic with a dataclass, a tuple of structs, a set and a mixed decode: only the two mixed bodies differ. `adapter_for` still raises `DefinitionError` for a mixed declared type, as documented. Speed for a small body: 11.8 us before and 11.9 us after, then 12.4 and 12.4 (noise).
- Test:

      def test_a_body_mixing_libraries_is_an_encoding_error():
          with pytest.raises(RequestEncodingError, match="msgspec and pydantic"):
              AdapterRegistry().encode([PydanticRef(name="x"), StructRef("y")])

  It fails on the current code (`DefinitionError`).

## adapters.registry-03: No test registers two rules
- Verdict:   confirmed -- mutants 1, 4 and 20 pass the full `tests` folder and each fails the proposed test
- Final severity: low
- Where:     `register` line 58, `adapter_for` lines 69-71, `encode` lines 109-111
- Type:      test
- Severity:  low
- Problem:   `register` promises that the latest registration is asked first. Reversing that order, or asking only the newest rule when decoding or encoding, passes every test. Every test registers exactly one rule.
- Evidence:  Mutations 1, 4 and 20 survive the full `tests` folder and `examples/pokemon/tests`.
- Fix:       Add to `tests/test_adapters.py`:

      class Named:
          def __init__(self, name): self.name = name
          def decode(self, content, target): return self.name
          def encode(self, value): return self.name.encode()

      def test_the_latest_registration_wins_and_older_ones_still_apply():
          registry = AdapterRegistry()
          registry.register(lambda kind: kind in (complex, range), Named("old"))
          registry.register(lambda kind: kind is complex, Named("new"))
          assert registry.decode(b"1", complex) == "new"
          assert registry.encode(1j)            == b"new"
          assert registry.decode(b"1", range)   == "old"
          assert registry.encode(range(1))      == b"old"

- Trade-off: None for the library: a test only. It passes on the unchanged module and fails on each of mutations 1, 4 and 20.
- Test:      The test above.

## adapters.registry-04: No test checks that the registry keeps its adapters
- Verdict:   confirmed -- mutant 8 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `pick_adapter`, lines 83-90
- Type:      test
- Severity:  low
- Problem:   If the registry built a new adapter on every call, each `PydanticAdapter` would lose its `TypeAdapter` cache. Every response would rebuild the validator. No test notices.
- Evidence:  Mutation 8 (`if True:`) survives the full `tests` folder and `examples/pokemon/tests`. Cost, with `timeit` best of 5, decoding `list[Card]` of one item on 3.14: 9.5 us shared, 81 us when `registry.shared` is cleared before each call.
- Fix:       Add to `tests/test_adapters.py`:

      def test_a_registry_keeps_one_adapter_per_library():
          registry = AdapterRegistry()
          assert registry.adapter_for(int) is registry.adapter_for(str)

- Trade-off: None for the library: a test only. It passes on the unchanged module and fails on mutation 8.
- Test:      The test above.

## Elsewhere
None.

## Mutations
The unmutated copy passed: 1603 passed, 1 skipped. Every row ran the full `tests` folder on Python 3.14 with `-x`. Survivors also ran `examples/pokemon/tests` (14 passed). All mutants compiled and imported.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 58 | `register` appends, so the oldest rule is asked first | tests, pokemon | survived | 03 |
| 2 | 70 | `adapter_for` ignores rules | tests | caught | |
| 3 | 70 | `adapter_for` inverts a rule | tests | caught | |
| 4 | 69 | `adapter_for` asks only the newest rule | tests, pokemon | survived | 03 |
| 5 | 76 | Mixing allowed up to two libraries | tests | caught | |
| 6 | 77 | Mixed names in reverse order | tests | caught | |
| 7 | 82 | Default is `pydantic` | tests | caught | |
| 8 | 83 | Adapters are not kept | tests, pokemon | survived | 04 |
| 9 | 83 | One slot shared by all libraries | tests | caught | |
| 10 | 85 | `pydantic` maps to `MsgspecAdapter` | tests | caught | |
| 11 | 86 | `msgspec` maps to `PydanticAdapter` | tests | caught | |
| 12 | 87 | `stdlib` maps to `PydanticAdapter` | tests | caught | |
| 13 | 94 | `decode` skips rules | tests | caught | |
| 14 | 98 | `convert` skips rules | tests | caught | |
| 15 | 99 | `convert` skips the `ModelConverter` check | tests | caught | |
| 16 | 100 | `convert` raises `ConfigurationError` | tests | caught | |
| 17 | 101 | Message drops the adapter's name | tests | caught | |
| 18 | 110 | `encode` ignores rules | tests | caught | |
| 19 | 110 | `encode` gives rules the value, not its class | tests | caught | |
| 20 | 109 | `encode` asks only the newest rule | tests, pokemon | survived | 03 |
| 21 | 112 | `encode` reads the class, not the contents | tests | caught | |
| 22 | 44 | All registries share one rule list | tests | caught | |

## Considered and kept
- The class docstring says a type naming a model "anywhere in it" goes to that library, but a dataclass or `TypedDict` field is not read. This is adapters.dumping-E1, already handled by adapters.libraries-04. Not repeated.
- A `pydantic.dataclasses` dataclass goes to `StdlibAdapter`, a circular body raises `RecursionError`, and `value_libraries` is slow on large bodies. All three are in `adapters.libraries` (01, 02, 03).
- Registered rules see only the whole declared type, or the body's own class. A rule for `Ref` does not serve `list[Ref]`. The `register` docstring says so.
- `pick_adapter`, `rules` and `shared` are public though only this module uses them. `pick_adapter` is in `tests/public_interface.txt`. Hiding it would change the public names and fix nothing.
- `pick_adapter` has no lock. Two threads can each build an adapter for one library; one replaces the other. The only loss is a cache entry.
- `register` does not check its arguments. The type hints describe them, and a wrong call fails on first use.
- `pick_adapter` builds the `kinds` dict only on a miss, at most once per library.
- `convert` repeats the protocol check in `engine/responses.py`. The engine sees only the registry, which has `convert`, so the check is needed here.

## Unproven
None.
