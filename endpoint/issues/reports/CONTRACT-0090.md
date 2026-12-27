---
id: CONTRACT-0090
title: "`type_argument` returns `Callable[P, int]` with `P` unfilled, even where it was filled"
type: contract
severity: low
status: unverified
where: "src/endpoint/binding/generics.py:46"
symbol: "type_argument"
files:
  - "src/endpoint/binding/generics.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "submission/fix-2026-12-26/paramspec-type-argument"
question: ""
answer: ""
note: "Found while fixing the open reports of 2026-12-26. Not caused by those fixes. CONTRACT-0084 fixed the same for a `*Ts`."
commits: []
duplicate_of: ""
---

## Problem

A class with a `**P` fills a generic base with a type that uses it.

- **Actual:** the type is returned with `P` in it, whether the instance names it or not.
- **Expected:** `Callable[[str], int]` for the second, and `DefinitionError` for the first, as for a `T` or a `*Ts`.
- **Who meets it:** nobody found. A `Callable` is not a response model.

## Evidence

```python
from collections.abc import Callable
from endpoint import type_argument

class Link[T]: ...
class Calls[**P](Link[Callable[P, int]]): ...

for value in (Calls(), Calls[[str]]()):
    print(type_argument(value, Link))
```

```text
collections.abc.Callable[P, int]
collections.abc.Callable[P, int]
```

The same on Python 3.14.3 and 3.12.10 with current dependencies, and on 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. Run at 739e963.

## Cause

Not traced. The arguments of a `**P` are not filled in, and an open `ParamSpec` is not counted as open.

## Context

- **Related:** CONTRACT-0084

## Fix

Fill it, or refuse any type that still holds a `ParamSpec`.

- **Tried:** no

## Test

In `tests/test_adapters.py`, beside the variadic cases: both values above.

## Verified
