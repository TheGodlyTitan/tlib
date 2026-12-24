# adapters.fields
Verdict: minor changes
Verified: 2026-12-23, 5 confirmed, 2 revised, 0 rejected

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

## adapters.fields-01: `open_alias` stops at a `NewType`
- Verdict:   revised -- reproduced on 3.12 and 3.14 and the fix passes on both; no example, doc or test uses `NewType`, so low by brief.md's caller rule
- Final severity: low
- Correction: Severity only. It still must land before or with adapters.structure-01, which is medium and whose `NewType` id case (`CardId | Card`) needs it. It owns the `open_alias` change of adapters.structure-E1 and the `NewType` part of adapters.structure-02. Checked together with adapters.structure-01: full tests pass. With adapters.fields-02 applied, the branch cannot go before `return target` as the Fix says: put it first in the loop, before `alias = ...`, and end it with `continue`.
- Decision: With the fix, an operation returning a `NewType` of `str` gives the body text (`'"abc"'`, quotes included) where a JSON body gives `'abc'` today. Accept that, as `-> str` does, or keep `NewType` out of the engine's text check?
- Where:     `open_alias`, lines 87-101
- Type:      bug
- Severity:  medium
- Problem:   This is adapters.structure-E1, and it is right. A `NewType` is not a class. `AdapterRegistry` finds no Pydantic or msgspec model behind the name, so it picks `StdlibAdapter`, which returns the plain dictionary typed as the model. A `NewType` of a date or dataclass is returned unbuilt. A response declared as a `NewType` of `bytes` is parsed as JSON and gives a `str`. This finding owns the `open_alias` change that adapters.structure-01 and -02 need.
- Evidence:  Same on 3.12 and 3.14:

  ```python
  from datetime import date
  from typing import NewType
  import pydantic
  from endpoint import AdapterRegistry, PydanticAdapter, StdlibAdapter
  class Model(pydantic.BaseModel): id: int
  Named = NewType("Named", Model)
  print(repr(AdapterRegistry().decode(b'{"id":1}', Named)), repr(PydanticAdapter().decode(b'{"id":1}', Named)))
  print(repr(StdlibAdapter().convert("2026-01-02", NewType("Day", date))))
  ```
  ```
  {'id': 1} Model(id=1)
  '2026-01-02'
  ```
  An operation `def raw(self) -> Raw` with `Raw = NewType("Raw", bytes)`, served `b'"abc"'` as JSON, returns `'abc'`.
- Fix:       Import `NewType` from `typing`, and in the loop of `open_alias`, before its `else`. Say so in the docstring.

  ```python
          elif isinstance(target, NewType):
              target = target.__supertype__
  ```
  If adapters.fields-02 is applied, this branch goes before its `return target`.
- Trade-off: `open_alias` is also used by `binding/resolve.py` and `engine/responses.py`, so a `NewType` now acts like the type it names there too. One result that works today changes: `-> Txt`, with `Txt = NewType("Txt", str)` and a JSON body `"abc"`, gives `'abc'` now and `'"abc"'` after, because `-> str` means the raw text. `-> Raw` gives `b'"abc"'`, which is what its type says. The owner should decide on the `str` case. A `NewType` of a dataclass used as a parameter is refused the same way before and after. Time for 10,000 objects of ten fields: 346 ms before; 357, 361 and 375 ms after (3 to 8%, noisy), because each value that is not an alias now meets one more `isinstance`. adapters.structure-07 keeps plain scalars out of this path.
- Test:      `build("2026-01-02", NewType("Day", date)) == date(2026, 1, 2)`, and the registry with a `NewType` of a Pydantic model. Both fail on the snapshot and pass with the fix.

## adapters.fields-02: Some annotations that cannot be resolved escape raw, or pass unchecked
- Verdict:   confirmed -- all four outputs and `check_operations` reproduced on 3.12 and 3.14; fix and test pass on both. Only the class name of a parameter's error message changes place, as the trade-off says
- Final severity: low
- Where:     `open_alias`, lines 93-101; `declared_types`, line 64
- Type:      bug
- Severity:  low
- Problem:   `DefinitionError` is promised for an annotation that cannot be resolved. Three cases break this. (1) A `type` alias that names a `TYPE_CHECKING` import raises a bare `NameError`, as a response and as a field. `check_operations` raises it too. (2) `declared_types` catches only `NameError`, so a dotted name that does not exist raises `AttributeError`, and a bad string raises `SyntaxError`. `binding/hints.py` already lists all of these as `UNRESOLVED`. (3) An alias whose value raises `AttributeError` is silently returned as it is, because `hasattr` swallows the error. The response is then not checked at all.
- Evidence:  Same on 3.12 and 3.14:

  ```python
  from __future__ import annotations
  import decimal
  from dataclasses import dataclass
  from typing import TYPE_CHECKING
  from endpoint import StdlibAdapter
  from endpoint.adapters import open_alias
  if TYPE_CHECKING:
      from nowhere import Ghost
  build = StdlibAdapter().convert
  type Lazy = list[Ghost]
  type X = decimal.Missing
  @dataclass
  class Dotted: x: decimal.Missing
  @dataclass
  class Bad: x: "list[int"
  for value, target in (([1], Lazy), ({"x": 1}, Dotted), ({"x": 1}, Bad), ({"a": 1}, X)):
      try: print(repr(build(value, target)))
      except Exception as e: print(type(e).__name__, e)
  ```
  ```
  NameError name 'Ghost' is not defined
  AttributeError module 'decimal' has no attribute 'Missing'
  SyntaxError Forward reference must be an expression -- got 'list[int'
  {'a': 1}
  ```
- Fix:       The alias is told apart by its class name, so that `hasattr` does not read the value. A check on `type(target).__value__` is not enough: `typing_extensions.TypeAliasType` sets `__value__` on the instance.

  ```python
  UNRESOLVED = (NameError, TypeError, AttributeError, SyntaxError)
  """What evaluating an annotation raises where it cannot be resolved."""

  # declared_types
      except UNRESOLVED as exc:

  # open_alias, the whole loop
      while True:
          origin = get_origin(target)
          alias  = origin if is_alias(origin) else target
          if not is_alias(alias):
              return target
          try:
              value = alias.__value__
          except UNRESOLVED as exc:
              raise DefinitionError(
                  f"type alias {alias.__name__} cannot be resolved at "
                  f"runtime: {exc}",
              ) from exc
          if alias is origin:
              filled = dict(zip(origin.__type_params__, get_args(target)))
              value  = fill_type(value, filled)
          target = value


  def is_alias(target: Any) -> bool:
      """Return whether this is a ``type`` alias, without reading it."""
      # By name, since `typing_extensions` has a class of its own.
      return type(target).__name__ == "TypeAliasType"
  ```
- Trade-off: For a parameter annotated with such an alias, the message is now "type alias Lazy cannot be resolved at runtime: ..." and no longer names the operation and parameter ("'O.f' annotates 'ids' with a type alias ..."). The class is still `DefinitionError`. The cause is that `resolve.names_options` calls `open_alias` first and catches only `UNRESOLVED`. An object that only has a `__value__` attribute is no longer opened; `typing` and `typing_extensions` aliases both still are. Time for 10,000 objects: 346-347 ms before, 356-362 ms after (about 3%).
- Test:      The `Lazy` alias as response and as field, and `Dotted`, raise `DefinitionError`.

## adapters.fields-03: A `*Ts` parameter takes only its first argument
- Verdict:   revised -- the refusals reproduce on 3.12 and 3.14, but the fix as written still refuses two items for a bare `Row`: `tuple[Unpack[tuple[Any, ...]]]` has one member
- Final severity: low
- Correction: In `fill_type`, do not fill a `*Ts` nothing gives; `Unpack` is then not needed. `bind_arguments` is as written. Alone this passes the full tests on 3.12 and 3.14:
  ```python
      if any(
          isinstance(name, TypeVarTuple) and name not in filled
          for name in parameters
      ):
          # ``tuple[*Ts]`` with nothing for `Ts`: ``tuple[Any]`` is one item.
          return tuple if get_origin(hint) is tuple else Any
      given: list[Any] = []
      for name in parameters:
          if isinstance(name, TypeVarTuple):
              given.extend(filled[name])
          else:
              given.append(filled.get(name, Any))  # argument_for with -04
      return hint[tuple(given)]
  ```
  A bare generic *alias* with `*Ts` is not filled at all, so it is only mended with adapters.fields-04. This finding owns the `fields.py` pairing; adapters.generics-05 owns `type_arguments`.
- Where:     `member_types`, line 40; `open_alias`, line 96; `fill_type`, line 111
- Type:      bug
- Severity:  low
- Problem:   Arguments are paired with parameters by `zip`, so `*Ts` gets one. `Row[int, str]` with a field `tuple[*Ts]` becomes `tuple[int]`, and a valid response is refused. A bare `Row` becomes `tuple[Any]` and refuses two items too. A generic alias does the same. No example uses variadic generics.
- Evidence:  Same on 3.12 and 3.14:

  ```python
  @dataclass
  class Row[*Ts]: cells: tuple[*Ts]
  type Many[*Ts] = tuple[*Ts]
  build({"cells": [1, "a"]}, Row[int, str])
  build([1, "a"], Many[int, str])
  print(open_alias(Many[int, str]))
  ```
  ```
  ResponseValidationError ... $.cells: expected 1 item(s), got 2
  ResponseValidationError ... $: expected 1 item(s), got 2
  tuple[int]
  ```
- Fix:       Import `TypeVarTuple` and `Unpack` from `typing`. Use `bind_arguments` in place of both `dict(zip(...))` calls.

  ```python
  def bind_arguments(
      parameters: tuple[Any, ...], args: tuple[Any, ...],
  ) -> dict[Any, Any]:
      """Pair type parameters with arguments, a ``*Ts`` taking several."""
      for at, parameter in enumerate(parameters):
          if isinstance(parameter, TypeVarTuple) and args:
              stop = len(args) - (len(parameters) - at - 1)
              return {
                  **dict(zip(parameters[:at], args)),
                  parameter: args[at:stop],
                  **dict(zip(parameters[at + 1:], args[stop:])),
              }
      return dict(zip(parameters, args))

  # fill_type, in place of its last line
      given: list[Any] = []
      for name in parameters:
          if isinstance(name, TypeVarTuple):
              given.extend(filled.get(name, (Unpack[tuple[Any, ...]],)))
          else:
              given.append(filled.get(name, Any))
      return hint[tuple(given)]
  ```
  A dataclass that extends `Row[int, str]` needs adapters.fields-E1 as well.
- Trade-off: About 20 lines for a rare kind of model. `Row[()]` reads as a bare `Row`. Time unchanged (346-389 ms against 346-347 ms, the last run noisy); the new code runs only for generic hints.
- Test:      `Row[int, str]`, a bare `Row`, and `type Many[A, *Ts] = tuple[A, *Ts]` with three items.

## adapters.fields-04: A type parameter's default is ignored unless the class is subclassed
- Verdict:   confirmed -- reproduced on 3.14; fix and test pass on 3.14, and 3.12 skips the test. Covers adapters.generics-E1. A class mounted or subscripted is adapters.generics-03, a different change
- Final severity: low
- Where:     `fill_type`, lines 107 and 111; `open_alias`, line 99; `member_types`, line 40
- Type:      bug
- Severity:  low
- Problem:   `generics.type_arguments` says a parameter nothing fills takes its default. `fill_type` gives it `Any`, and a bare alias is not filled at all. So with `class Page[T = Card]`, a subclass of `Page` builds a `Card`, but `Page` itself, a `page: Page` field and a bare alias return raw dictionaries. Defaults need Python 3.13, or `typing_extensions.TypeVar`. No example uses them.
- Evidence:  Python 3.14:

  ```python
  @dataclass
  class Card: id: int
  @dataclass
  class Page[T = Card]: item: T
  @dataclass
  class Sub(Page): pass
  type Items[T = Card] = list[T]
  print(build({"item": {"id": 1}}, Sub))
  print(build({"item": {"id": 1}}, Page))
  print(build([{"id": 1}], Items))
  ```
  ```
  Sub(item=Card(id=1))
  Page(item={'id': 1})
  [{'id': 1}]
  ```
- Fix:       Import `has_default` from `.generics`.

  ```python
  def argument_for(parameter: Any, filled: Mapping[Any, Any]) -> Any:
      """Return what fills a parameter: its argument, default or `Any`."""
      if parameter in filled:
          return filled[parameter]
      if has_default(parameter):
          return fill_type(parameter.__default__, filled)
      return Any

  # fill_type
          return argument_for(hint, filled)
      ...
      return hint[tuple(argument_for(name, filled) for name in parameters)]

  # open_alias, the bare alias branch
              target = fill_type(target.__value__, {})
  ```
  With adapters.fields-02, the last line is instead filling `value` for a bare alias too.
- Trade-off: A bare `Page` with a default is now checked, so data that does not fit the default raises where it passed. A bare generic alias now has `Any` where it had a `TypeVar`; the walk treats both alike. With adapters.fields-03, `argument_for` must be used for its non-variadic names. Time unchanged (342-365 ms against 346-347 ms).
- Test:      The three builds above give a `Card` (skip below 3.13).

## adapters.fields-05: Every object fills every field's type, even for a class with no parameters
- Verdict:   confirmed -- measured, best of 25, three alternating runs: 343-355 ms before, 302-306 ms after on 3.12 and 3.14; full tests pass
- Final severity: low
- Where:     `member_types`, lines 40-44
- Type:      performance
- Severity:  low
- Problem:   `member_types` runs for every dataclass and `TypedDict` object decoded. It calls `fill_type` for each field, although a class with no type parameters and no generic base has nothing to fill.
- Evidence:  10,000 dataclasses of ten fields, best of 7, three alternating runs each:

  ```python
  import json, time
  @dataclass
  class R:
      a: int; b: str; c: str; d: float; e: bool
      f: str | None; g: int | None; h: list[str]; i: str; j: str
  row = dict(a=1, b="x", c="y", d=1.5, e=True, f=None, g=3, h=["a", "b"], i="q", j="z")
  rows = json.loads(json.dumps([row] * 10000))
  best = []
  for _ in range(7):
      t = time.perf_counter(); build(rows, list[R]); best.append(time.perf_counter() - t)
  print(round(min(best) * 1000, 1))
  ```
  ```
  3.12: before 339.8, 352.1, 353.4 ms   after 304.0, 315.6, 308.7 ms
  3.14: before 353.7, 351.1, 349.3 ms   after 317.0, 318.1, 309.9 ms
  ```
- Fix:

  ```python
      parameters = getattr(kind, "__parameters__", ())
      if not parameters and not getattr(kind, "__orig_bases__", None):
          return dict(declared_types(kind))
      filled = dict(zip(parameters, get_args(target)))
  ```
- Trade-off: Three more lines for about 10% on large responses. A field written as a bare generic alias stays the alias where it became `Alias[Any]`; the walk treats both alike. With adapters.fields-04 this still holds, since a class with no parameters and no generic base has no default to apply.
- Test:      None needed; behavior does not change.

## adapters.fields-06: Nothing checks that a dataclass can name a class declared in its own body
- Verdict:   confirmed -- mutant 8 passes the full `tests` folder and fails the proposed test, which passes unchanged on 3.12 and 3.14
- Final severity: low
- Where:     `declared_types`, line 62
- Type:      test
- Severity:  low
- Problem:   `localns` is passed only for a `TypedDict`. For a dataclass it must stay `None`, or `get_type_hints` no longer reads the class's own names, and `kind: "Kind"` with a nested `Enum` stops resolving. Nested enums are common in models. Passing `localns` to every class leaves the suite passing.
- Evidence:  Mutation 8 below: `1603 passed, 1 skipped`. On that copy the test below raises `DefinitionError: ... name 'Kind' is not defined`.
- Fix:       Add the test. No source change.
- Trade-off: None. It passes on the snapshot on 3.12 and 3.14.
- Test:

  ```python
  def test_a_dataclass_names_a_class_of_its_own():
      @dataclass
      class Owner:
          class Kind(Enum):
              A = "a"
          kind: "Kind"

      assert StdlibAdapter().convert({"kind": "a"}, Owner).kind is Owner.Kind.A
  ```

## Elsewhere
### adapters.fields-E1: A generic base with `*Ts` is filled with one argument
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; neither adapters.fields-03 nor adapters.generics-05 alone fixes it
- Final severity: low
- Correction: Fix, on top of adapters.generics-05 (which maps `Ts` to a tuple of types). With it, full tests pass on 3.12 and 3.14. Import `Unpack`, and in `fill_parameters`:
  ```python
          args = tuple(
              one for item in given for one in fill_item(item, filled)
          )

  def fill_item(item: Any, filled: Mapping[Any, Any]) -> tuple[Any, ...]:
      """Return one argument filled, a filled ``*Ts`` giving several."""
      inner = get_args(item)
      if get_origin(item) is Unpack and inner[0] in filled:
          return tuple(filled[inner[0]])  # `tuple()` for mypy
      return (fill_parameters(item, filled),)
  ```
  Test: `class Sub(Row[int, str])` decodes `{"cells": [1, "a"]}` as `(1, "a")`.
- Owner: adapters.generics-05
- Module:    adapters.generics
- Severity:  low
- Problem:   `type_arguments` pairs a base's parameters with its arguments by `zip`, so `class Sub(Row[int, str])` fills `*Ts` with `int` only, and valid data is refused. Same shape as adapters.fields-03, which can share its `bind_arguments`. `fill_parameters` also needs to splat the result; not tried.
- Evidence:  Same on the snapshot and with adapters.fields-03 applied:

  ```python
  from dataclasses import dataclass
  from endpoint import StdlibAdapter
  @dataclass
  class Row[*Ts]: cells: tuple[*Ts]
  @dataclass
  class Sub(Row[int, str]): pass
  StdlibAdapter().convert({"cells": [1, "a"]}, Sub)
  ```
  ```
  ResponseValidationError response does not satisfy <class '__main__.Sub'>: $.cells: expected 1 item(s), got 2
  ```

## Mutations
Each was made alone in a copy and run against the whole `tests` folder with `-x` on Python 3.14. The unchanged copy passed (1603 passed, 1 skipped). A deliberately broken copy failed to import, so the copy was the one tested.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 40 | `member_types` fills nothing | all of `tests` | caught | None needed |
| 2 | 107 | An unfilled `TypeVar` stays itself, not `Any` | all of `tests` | survived | No change in decoding: the walk treats a `TypeVar` as `Any` |
| 3 | 107 | Every `TypeVar` becomes `Any` | all of `tests` | caught | None needed |
| 4 | 48 | Drop `lru_cache` | all of `tests` | caught | None needed |
| 5 | 48 | Unbounded cache | all of `tests` | survived | The bound only limits memory; a test would fix the number for no gain |
| 6 | 64 | Do not convert `NameError` | all of `tests` | caught | None needed |
| 7 | 62 | No `localns` for a `TypedDict` | all of `tests` | caught | None needed |
| 8 | 62 | `localns` for dataclasses too | all of `tests` | survived | adapters.fields-06 |
| 9 | 73-76 | No `TypedDict` base update | all of `tests` | caught | None needed |
| 10 | 73 | Drop `reversed` | all of `tests` | survived | Differs only if two bases give one key different types, which type checkers reject |
| 11 | 75 | Drop the `is_typeddict(origin)` guard | all of `tests` | survived | The other bases (`Generic`, `TypedDict`) add no fields |
| 12 | 74 | Use `base`, not its origin | all of `tests` | caught | None needed |
| 13 | 77 | A `TypedDict` falls through to the MRO walk | all of `tests` | survived | Equivalent: the walk finds every key on `kind` itself and fills nothing |
| 14 | 81 | Walk the MRO backwards | all of `tests` | survived | Differs only where an override reuses the base's old-style `TypeVar`; too contrived |
| 15 | 83 | Every field counts as `kind`'s own | all of `tests` | caught | None needed |
| 16 | 93 | Open one alias step only | all of `tests` | caught | None needed |
| 17 | 95 | Do not open a generic alias | all of `tests` | caught | None needed |
| 18 | 98 | Do not open a bare alias | all of `tests` | caught | None needed |
| 19 | 97 | Open a generic alias without filling it | all of `tests` | caught | None needed |
| 20 | 109 | Drop `isinstance(hint, type)` | all of `tests` | caught | None needed |
| 21 | 111 | An unfilled parameter stays, not `Any` | all of `tests` | survived | As mutation 2 |
| 22 | 116 | `wire_name` ignores the alias | all of `tests` | caught | None needed |
| 23 | 116 | Drop `str()` | all of `tests` | survived | Matters only for an alias that is not text, which the annotation does not promise |
| 24 | 123 | No recursion into bases | all of `tests` | caught | None needed |
| 25 | 125 | Skip a class's own type parameters | all of `tests` | caught | None needed |
| 26 | 125 | A base's parameter wins over the class's own of the same name | all of `tests` | survived | No difference seen on 3.12 or 3.14: a generic `TypedDict` reusing `T` still builds. Python scopes a class's own parameters itself, and base keys are overwritten by the update loop |

## Considered and kept
- **adapters.structure-E1** is right. It is adapters.fields-01.
- **`member_types` fills an unfilled parameter with `Any`** while `generics.fill_parameters` leaves it. They answer different questions, and `binding/generics.py` needs the parameter left open.
- **`declared_types` returns a cached dictionary.** No caller changes it.
- **A field named like its type** (`date: date | None = None`) resolves correctly on 3.12 and 3.14.
- **`type A = A` would loop for ever.** It is a circular declaration that type checkers reject.
- **A quoted name inside an alias value** (`type Q = list["Card"]`) is returned unbuilt. An alias value is read lazily, so the quotes are never needed.
- **`fill_type` is in `__all__` but used only here.** It costs nothing.
- **`open_alias` is not about fields.** Moving it would only change internal imports.

## Unproven
None.
