---
id: CONTRACT-0086
title: "`type_argument` refuses `Row[*tuple[int]]`, which names exactly one type"
type: contract
severity: low
status: rejected
where: "src/endpoint/binding/generics.py:98"
symbol: "type_argument"
files:
  - "src/endpoint/binding/generics.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "submission/ep17-type-argument-one-item-tuple"
question: "`Row[*tuple[int]]` means `Row[int]`. Give `int` (a), or leave the `DefinitionError` (b)? Recommended: (b), nobody writes a tuple of one type there, and `Row[int]` works"
answer: "Accept the recommendation. (Owner, 2026-12-26)"
note: "The owner chose to leave this as it is, as recommended."
commits: []
duplicate_of: ""
---

## Problem

`Row[*tuple[int]]` is another way to write `Row[int]`.

- **Actual:** `DefinitionError`: "this Row does not say what fills Row[Ts]".
- **Expected:** `int`, or an error that does not say the type is missing.
- **Who meets it:** nobody was found.

## Evidence

```python
from endpoint import type_argument
class Row[*Ts]: ...
print(type_argument(Row[int](), Row))
type_argument(Row[*tuple[int]](), Row)
```

```text
<class 'int'>
DefinitionError: this Row does not say what fills Row[Ts]; name it on the field, ...
```

Python 3.12.10 and 3.14.3, and the oldest supported dependencies on 3.12, give the same.

## Cause

Python keeps `*tuple[int]` as one unpacked argument, and `type_argument` refuses every unpacked one without looking inside.

## Context

- **Must keep working:** `Row[*tuple[int, ...]]` is refused
- **Related:** CONTRACT-0068

## Fix

Open an unpacked tuple of a fixed length before counting what fills `*Ts`.

- **Tried:** no
- **Behavior changes:** `int` where an error was raised
- **Trade-offs:** more code for a form nobody writes

## Test

In `endpoint/tests/test_adapters.py`, beside the variadic cases: `Linked[*tuple[int]]()` gives `int`.

## Verified

2026-12-26: the evidence still gives the reported output. The owner accepted it as intended.
