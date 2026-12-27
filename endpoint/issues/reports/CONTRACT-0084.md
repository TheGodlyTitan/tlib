---
id: CONTRACT-0084
title: "`type_argument` returns a type that still names an unfilled `*Ts`"
type: contract
severity: low
status: fixed
where: "src/endpoint/binding/generics.py:116"
symbol: "type_argument"
files:
  - "src/endpoint/binding/generics.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "submission/ep17/generics/type-argument-nested-variadic"
question: "Today `type_argument` gives `tuple[*Ts]` where nothing filled `*Ts`, and a value then decodes untyped. Raise `DefinitionError` as for an unfilled `T` (a), or leave it (b)? Recommended: (a), in type_argument alone, since the docstring promises a raise"
answer: "Apply the recommendation. (Owner, 2026-12-26)"
note: "Found while fixing CONTRACT-0068, which covers a `*Ts` that is the argument itself and not one inside another type"
commits:
  - "668f782665ab8ffea41f73cfd4e2814edca25ad5"
duplicate_of: ""
---

## Problem

A class passes its `*Ts` on inside another type, such as `Link[tuple[*Ts]]`, and an instance is made without arguments.

- **Actual:** `type_argument` returns `tuple[*Ts]`, and decoding with it gives plain dictionaries with no error.
- **Expected:** `DefinitionError`, as for a class with a plain `T` in the same place.
- **Who meets it:** nobody was found. No example has a `*Ts` generic.

## Evidence

```python
from endpoint import StdlibAdapter, DefinitionError, type_argument

class Link[T]: ...
class Row[*Ts](Link[tuple[*Ts]]): ...
class Rows[*Ts](Row[*Ts]): ...
class One[A](Link[tuple[A]]): ...

for value in (Row[int, str](), Row(), Rows(), One()):
    try: print(type(value).__name__, "->", type_argument(value, Link))
    except DefinitionError as exc: print(type(value).__name__, "-> DefinitionError")
print(StdlibAdapter().convert([{"id": 1}], type_argument(Row(), Link)))
```

```text
Row -> tuple[int, str]
Row -> tuple[typing.Unpack[Ts]]
Rows -> tuple[typing.Unpack[Ts]]
One -> DefinitionError
({'id': 1},)
```

Python 3.12.10 and 3.14.3, and the oldest supported dependencies on 3.12, print the same.

## Cause

`type_argument` ends by asking `open_parameters` what is still open, which counts a `TypeVar` and not a `TypeVarTuple`.

## Context

- **Callers:** SDK code; `examples/pokemon/client.py` has a plain `T`
- **Same fault elsewhere:** `Callable[P, int]` with an unfilled `**P` is returned too. No model can be built from it
- **Must keep working:** what a mount and an operation accept, such as a mount returning `Only[()]`. CONTRACT-0068 rejected counting a `TypeVarTuple` in `open_parameters` for that reason
- **Related:** CONTRACT-0068

## Fix

In `type_argument` alone, also refuse a `found` that holds a `TypeVarTuple` below its top level.

- **Tried:** no
- **Behavior changes:** an error where an open type was returned
- **Trade-offs:** none known

## Test

In `endpoint/tests/test_adapters.py`, beside the variadic cases: `Row()` and `Rows()` raise `DefinitionError`, and `Row[int, str]()` still gives `tuple[int, str]`.

## Verified

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. Reproduced from the evidence at f513489. The new test failed before the change and passes after it on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. The full suite, mypy, pyright, ruff, the coverage gate and the package check pass on the finished branch, but for TEST-0119 with the oldest dependencies. Checked by the session that made the change, not by a separate checker.
