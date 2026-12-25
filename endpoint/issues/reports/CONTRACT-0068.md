---
id: CONTRACT-0068
title: "`type_argument` returns `Ts` itself instead of raising when nothing filled it"
type: contract
severity: low
status: fixed
where: "src/endpoint/binding/generics.py:87"
symbol: "type_argument"
files:
  - "src/endpoint/binding/generics.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-002/binding.generics-02"
question: ""
answer: ""
note: ""
commits:
  - "d334ff8b2324f14d1442df2a15c12171c752427e"
duplicate_of: ""
---

## Problem

For a class generic in `*Ts`, an instance that was never given a type returns the parameter itself. A caller then passes `Ts` on as a model.

- **Actual:** `Ts`, `Unpack[Ts]` or `*tuple[int, ...]`.
- **Expected:** `DefinitionError`. The docstring says it raises "If nothing fills the parameter", and `binding/generics.py:89` says "Several, or none, are no type to build".
- **Who meets it:** a `*Ts` generic used with `type_argument`, which no example has: low.

## Evidence

```python
from endpoint import DefinitionError, type_argument

class Row[*Ts]: ...
class Pair[A, *Ts](Row[*Ts]): ...

for label, value in (
    ("Row()", Row()), ("Row[()]()", Row[()]()), ("Pair()", Pair()),
    ("Row[*tuple[int, ...]]()", Row[*tuple[int, ...]]()), ("Row[int]()", Row[int]()),
):
    try: print(label, "->", type_argument(value, Row))
    except DefinitionError as exc: print(label, "-> DefinitionError")
```

```text
Row() -> Ts
Row[()]() -> Ts
Pair() -> typing.Unpack[Ts]
Row[*tuple[int, ...]]() -> *tuple[int, ...]
Row[int]() -> <class 'int'>
```

Python 3.12.10 and 3.14.3 print the same.

## Cause

- `type_argument` raises only when `found` is a tuple that does not hold one item (`binding/generics.py:90-94`).
- With nothing recorded, `found` stays the parameter, which is not a tuple. `open_parameters` does not count a `TypeVarTuple`.
- Through `Pair` the tuple holds one item, `Unpack[Ts]`, which is returned as the answer.

## Context

- **Known as U-19.**
- **Callers:** SDK code; none in the package.
- **Same fault elsewhere:** a `**P` class returns `P`. No model can be built from a parameter specification, so it is left.
- **Must keep working:** `Row[int]()` gives `int`; the `TypeVarTuple` cases in `tests/test_adapters.py`.
- **Useful:** `unfilled` builds the error. Import `Unpack` from `typing`.

Legacy HUNT-002/binding.generics-02 · local/endpoint/hunts/002/findings.md:97 · local/endpoint/hunts/002/modules/binding.generics.md:131

`endpoint/src/endpoint/binding/generics.py:87`, `type_argument`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-19 · remaining.md:158 · **U-19**, `binding.generics`: `type_argument` returns `Ts` itself for a class whose `*Ts` was never filled, instead of raising.

## Fix

```python
        if isinstance(found, tuple):
            found = found[0] if len(found) == 1 else parameter
        if (found is parameter or get_origin(found) is Unpack
                or getattr(found, "__unpacked__", False)):
            raise unfilled(kind, generic, parameter)
```

- **Tried:** yes. The first four lines raise and the last is unchanged. Suite, ruff, mypy, pyright clean on 3.12 and 3.14.
- **Behavior changes:** an error where a parameter or an unpacked tuple was returned.
- **Trade-offs:** none
- **Rejected:** counting `TypeVarTuple` in `open_parameters`: it changes what mounts and operations refuse.

## Test

In `endpoint/tests/test_adapters.py`, beside the `type_argument` cases: the first four values raise `DefinitionError`.

## Verified

- Reproduced on 3.12 and 3.14, and with the fix the first four values raise and `Row[int]()` gives `int`.
- Worth fixing although nobody was found to meet it: the returned `Ts`, passed on as a model, decodes to the plain dictionary with no error (`StdlibAdapter().convert({"id": 1}, type_argument(Row(), Row))` gives `{'id': 1}`), the docstring promises a raise, and the fix only moves an existing check out by one level.
- Applied together with binding.generics-01 and the adapter findings: full suite, ruff, mypy, pyright clean on both Pythons. The fix needs `Unpack` added to the `typing` import of `binding/generics.py`.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. With the source undone its 6 cases fail. Over about 2,500 comparisons the only new refusals are unfilled parameters and unpacked tuples. Row[*tuple[int]] is separate, in CONTRACT-0086. Integrated baseline at 2099786536831f4ac992154c0813c13598f53e7d: 3830 passed, 22 skipped, 2 xfailed on 3.12.10; 3851 passed, 1 skipped, 2 xfailed on 3.14.3; ruff, mypy, pyright and docstrings clean.
