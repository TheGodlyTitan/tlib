---
id: CONTRACT-0009
title: "A class's own parameter defaults are ignored"
type: contract
severity: low
status: stale
where: "src/endpoint/adapters/generics.py:37-38"
symbol: "type_arguments"
files:
  - "src/endpoint/adapters/generics.py"
  - "src/endpoint/adapters/fields.py"
  - "src/endpoint/binding/generics.py"
  - "tests/test_adapters.py"
depends:
  - "BUG-0026"
after: []
known_as:
  - "HUNT-001/adapters.generics-03"
question: ""
answer: ""
note: "A component mounted bare now uses its own type parameter's default. type_argument refusing a bare instance is deliberate, as a default would be a guess."
commits: []
duplicate_of: ""
---

## Problem

The docstring says a parameter nothing fills is absent "unless it declares a default". When `owner is declaring`, the result is always `{}`. On Python 3.13+, a component `Open[D = Card]` mounted as it is raises "which Open does not fill", and `type_argument(V(), V)` raises for `class V[D = Card]`. A subclass of either works.

## Evidence

Python 3.14:

      class Open[D = Card](Namespace[D]):
          PATH = "/r"
          @operation("GET", "/{key}")
          def one(self, key: int) -> D: ...
      # mounted as `def bare(self) -> Open`
      o.bare.one(1)   # DefinitionError: 'Open.one' returns D, which Open does not fill
      class V[D = Card]: pass
      type_argument(V(), V)   # DefinitionError: this V does not say what fills V[D]

**Shared by every finding in this report:**

Line numbers are those of `src/endpoint/adapters/generics.py`. Every fix was applied alone to a full copy of the snapshot. Each passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), ruff, and mypy. No fix depends on another.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/generics.py:36-39`:

```python
        `declaring` or a class derived from it.
    """
    if owner is declaring:
        return {}
```

## Context

- **Callers:** `type_arguments` is used at `endpoint/src/endpoint/adapters/fields.py:83`, `endpoint/src/endpoint/adapters/generics.py:54`, `endpoint/src/endpoint/binding/generics.py:79`, `endpoint/src/endpoint/operations/base.py:179`. Found by searching for the name.

Legacy HUNT-001/adapters.generics-03 · local/endpoint/hunts/001/findings.md:124 · local/endpoint/hunts/001/modules/adapters.generics.md:202

`endpoint/src/endpoint/adapters/generics.py:37-38`. `type_arguments`, lines 37-38

Baseline e69ba4588b2f. Recorded outcome blocked. See original/modules/adapters.generics.md:96, trace.md:21. Raised low, verdict revised, first check failed: regression, changes src+test, side effect -. Converted scope is historical. Revert 6eff4b2. Narrower successor HUNT-002/adapters.generics-02.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.generics-01, -02, -05, then -03 with its corrected `binding/generics.py`. adapters.generics-01 must catch the four errors listed under binding.generics-01.

**The verifier's correction. It wins over the first proposal below:**

Keep the `generics.py` and `fields.py` changes, and in `binding/generics.py` `type_argument` let the written argument come first. Full tests pass on 3.12 and 3.14 with this:
```python
    found = parameter
    if origin is not generic:
        found = type_arguments(origin, generic).get(parameter, parameter)
    found = fill_parameters(found, given)
    if found is parameter:
        found = type_arguments(generic, generic).get(parameter, parameter)
```
Add to the test: `type_argument(V[int](), V) is int`.

**First proposal:**

Return the defaults, and keep `declared_types` in terms of the class's own parameters (without the second part, `Page[int]` would be read as `Page[Card]`):

      # adapters/generics.py
      if owner is declaring:
          return {
              parameter: parameter.__default__
              for parameter in own_parameters(owner) if has_default(parameter)
          }

      # adapters/fields.py, declared_types
      # A class's own parameters are its caller's to fill, default or not.
      if declaring is not kind:
          hints[name] = fill_parameters(
              hint, type_arguments(kind, declaring),
          )

**Trade-offs and behavior changes:**

The two errors above become working calls. Explicit `Page[int]` is unchanged (checked). A bare generic dataclass with a default is still not built; that is E1.

## Test

`type_argument(Open(), Open) is Card`, and `convert({"item": 1}, Page[int]).item == 1` for `Page[D = Card]`. The existing suite passes with or without the `fields.py` guard, so the second assert is needed.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

revised -- the two errors reproduce on 3.14, but the fix as written makes `type_argument(V[int](), V)` return the default `Card` instead of `int`, with no error

2026-12-26: read again at f513489 for the change of status.

2026-12-26: on Python 3.14.3, a mounted `Open[D = Card]` decodes to Card, a dataclass field with a default is filled, and type_argument(V(), V) raises DefinitionError by design. Checked by the session that made the change, not by a separate checker.
