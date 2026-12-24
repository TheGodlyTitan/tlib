# adapters.converter
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## adapters.converter-01: `convert` promises text is read as the declared scalar, and two shipped adapters do not do it
- Verdict:   confirmed -- outputs reproduced on 3.12 and 3.14; `docs/guides/models.md` states the behaviour, so only the docstring is wrong
- Final severity: low
- Where:     `ModelConverter.convert` docstring, line 22
- Type:      contract
- Severity:  low
- Problem:   The public protocol says "Return `value` as `target`, text read as the declared scalar." The default `StdlibAdapter` leaves `int`, `float` and `bool` as strings. `DictAdapter` returns everything unchanged. The class docstring says every shipped adapter provides `convert`, so a reader takes the promise to cover them. With XML or CSV and the default adapter, `"false"` arrives in a `bool` field and is truthy. The behaviour is an accepted limit; only this docstring is wrong. It is low because `docs/guides/models.md` lines 16 to 18 state the truth, and the one shipped example that uses XML with `StdlibAdapter` (`nws`) declares only `str` fields.
- Evidence:  Same output on Python 3.12 and 3.14.

  ```python
  from dataclasses import dataclass
  from endpoint import *

  @dataclass
  class Row:
      count: int
      ratio: float
      live: bool

  value = {"count": "7", "ratio": "1.5", "live": "false"}
  for adapter in (StdlibAdapter(), AdapterRegistry(), DictAdapter()):
      print(type(adapter).__name__, adapter.convert(value, Row))
  ```

  ```
  StdlibAdapter Row(count='7', ratio='1.5', live='false')
  AdapterRegistry Row(count='7', ratio='1.5', live='false')
  DictAdapter {'count': '7', 'ratio': '1.5', 'live': 'false'}
  ```

  `PydanticAdapter` and `MsgspecAdapter`, given the same values, return `count=7 ratio=1.5 live=False`. `StdlibAdapter` does read some text: `Decimal` and `date` are built from strings.
- Fix:       Docstring only.

  ```python
      def convert(self, value: Any, target: Any) -> Any:
          """Return `value` as `target`.

          A text format gives every scalar as text. Whether it is read as
          the declared type is the adapter's choice: `StdlibAdapter`
          leaves an `int`, `float` or `bool` as the string it was.

          Raises
  ```

- Trade-off: No behaviour or signature change. The protocol no longer asks a user's own adapter to read text as scalars; no code checks or relies on that. In a copy with only this change: `tests` 1603 passed, 1 skipped (3.14); ruff and mypy clean; `lint_docs.py` clean on the module.
- Test:      None can check the wording. The behaviour it describes is what `docs/guides/models.md` already states.

## Elsewhere
### adapters.converter-E1: `MsgspecAdapter.convert` lets a `RecursionError` escape
- Verdict:   confirmed -- covered by adapters.msgspec-03
- Final severity: low
- Owner: adapters.msgspec-03
- Module:    adapters.msgspec
- Severity:  low
- Problem:   `ModelConverter.convert` says a value that does not satisfy the target raises `ResponseValidationError`. `StdlibAdapter.convert` turns `RecursionError` into that. `MsgspecAdapter.convert` catches only `msgspec.ValidationError`, so a very deep value for a recursive struct raises a bare `RecursionError`. It needs a direct `convert` call or a user's own codec: `XMLCodec` refuses deep bodies first, with `ResponseDecodingError` (checked at depth 1000 to 100000). This is not the JSON `decode` path of errors.request-E2.
- Evidence:

  ```python
  from __future__ import annotations
  import msgspec
  from endpoint import *

  class Node(msgspec.Struct):
      child: Node | None = None

  deep = {}
  for _ in range(100000):
      deep = {"child": deep}
  MsgspecAdapter().convert(deep, Node)
  ```

  ```
  3.12: RecursionError maximum recursion depth exceeded while deserializing an object
  3.14: RecursionError Stack overflow (used 2912 kB) while deserializing an object
  ```

## Mutations
Full `tests` folder, Python 3.14, in a copy of the snapshot. The unmutated copy passed: 1603 passed, 1 skipped.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 8 | Setup check: `raise RuntimeError` at import | `tests` | caught (exit 4, collection fails) | Shows the copy is what gets tested |
| 2 | 13 | Drop `@runtime_checkable` | `tests` | caught, 9 failed | |
| 3 | 21 | Rename the protocol's only method, so the protocol has no `convert` | `tests` | caught, 8 failed | |
| 4 | 21 | Rename `convert` to `build` | `tests` | caught, 8 failed | |
| 5 | 21 | Add a second member, `decode` | `tests` | caught, 1 failed (`test_public_interface`) | |
| 6 | 21 | Add a second member no adapter has | `tests` | caught, 8 failed | |
| 7 | 14 | Drop the `Protocol` base only | `tests` | not counted: the module does not import | Replaced by 8 |
| 8 | 13-14 | Drop the `Protocol` base and `@runtime_checkable` | `tests` | caught, 8 failed | |
| 9 | 21 | Swap the parameters in the signature | `tests` | caught, 1 failed (`test_public_interface`) | |
| 10 | 29 | Body `...` becomes `return None` | `tests` | survived | Equivalent: nothing calls or inherits the protocol's body |

## Considered and kept
- `Raises` names only `ResponseValidationError`, but `AdapterRegistry.convert` and `StdlibAdapter` can raise `DefinitionError`. That is a mistake in the declaration, not a bad value, and `ResponseAdapter.decode` documents the same way.
- `ModelConverter` is separate from `ResponseAdapter` although every shipped adapter has both. A user's adapter may be JSON only: `docs/guides/extending.md` says `convert` is needed only for other formats, and tests cover an adapter without it (`test_formats.py` line 346, `test_adapters.py` line 229).
- `runtime_checkable` only checks that an attribute named `convert` exists, not its signature. Type checkers cover the signature, and the two callers (`engine/responses.py` line 150, `adapters/registry.py` line 99) only need to tell "has `convert`" from "has not".
- The two callers raise different errors for a missing `convert`. Already recorded as errors.configuration-E1, against `adapters.registry`.

## Unproven
None.
