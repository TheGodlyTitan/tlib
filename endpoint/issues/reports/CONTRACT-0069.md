---
id: CONTRACT-0069
title: "A generic class whose default is another of its own parameters is not understood"
type: contract
severity: low
status: fixed
where: "src/endpoint/binding/generics.py:83"
symbol: "type_argument"
files:
  - "src/endpoint/binding/generics.py"
  - "src/endpoint/binding/__init__.py"
  - "src/endpoint/mounts/declared.py"
  - "tests/test_generics.py"
depends: []
after:
  - "BUG-0131"
known_as:
  - "HUNT-002/binding.generics-03"
question: "Today `type_argument` and `@mount` raise `DefinitionError` for `Two[int]`. Fill the default (a), which changes only what raised now, or leave it (b), where the user writes both arguments? Recommended: (b), nobody has such a class and the error is clear"
answer: "Fix it: (a), fill the default, in type_argument and in the mount"
note: "Legitimate: a default naming an earlier parameter is valid typing, and Endpoint refuses it."
commits:
  - "0588c393bf4a05f8850bd1640d9ff18572ec522a"
  - "07e5f67561af1410c7f8e726ceef1186262918c2"
duplicate_of: ""
---

## Problem

A user writes `class Two[A, B = A](Link[B])` and names it as `Two[int]`.

- **Actual:** `DefinitionError`: it "does not say what fills" the parameter. A mount returning `-> Two[int]` raises too: "mounts Two with A left open".
- **Expected:** `int`, which the default means.
- **Who meets it:** nobody here has such a class. It fails visibly, and `Two[int, int]` works.

## Evidence

```python
from typing import Generic
from typing_extensions import TypeVar
from endpoint.binding.generics import type_argument

A = TypeVar("A")
B = TypeVar("B", default=A)

class Link(Generic[A]): ...
class Two(Link[B], Generic[A, B]): ...  # on 3.13: class Two[A, B = A](Link[B])

for value in (Two[int, int](), Two[int]()):
    try: print(type_argument(value, Link))
    except Exception as exc: print(type(exc).__name__, str(exc)[:60])
```

```text
<class 'int'>
DefinitionError this Two does not say what fills Link[~A]; name it on the fi
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`bind_arguments` pairs `B` with its default, which is `A` itself, and nothing then looks `A` up. `Mount.resolve_child` sees `(int, A)` in `Two[int]` and calls `A` open. A subclass is right already, because `type_arguments` fills such a default.

## Context

- **Callers:** SDK code, such as `examples/pokemon/client.py:94`; none in the package. `binding/generics.py:70` is only the docstring's example
- **Same fault elsewhere:** the mount above (`mounts/declared.py`, the `open_parameters` call in `resolve_child`). adapters.generics-01 is the same kind of default in the adapters
- **Must keep working:** a class whose arguments were never recorded must still be refused
- **Useful:** `fill_parameters`

Legacy HUNT-002/binding.generics-03 · local/endpoint/hunts/002/findings.md:98 · local/endpoint/hunts/002/modules/binding.generics.md:216

`endpoint/src/endpoint/binding/generics.py:83`, `type_argument`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-16 · remaining.md:102 · **U-16**, `adapters.fields`: The default of a `*Ts` is ignored, and `class P[A, B = A]` used as `P[Card]` leaves `B` a dictionary.

## Fix

Fill each default from the arguments already bound, in order, so that a chain `C = B = A` works. Do it in `type_argument` and in the mount.

```python
# binding/generics.py; in `type_argument`, `given = fill_defaults(given)` after `bind_arguments`.
# Export it from `binding/__init__.py`, in the import and in `__all__`.
def fill_defaults(given):
    for name, each in given.items():
        if each == getattr(name, "__default__", None):
            given[name] = fill_parameters(each, given)
    return given

# mounts/declared.py, `resolve_child`, first under `if origin is not None:`
            given  = bind_arguments(own_parameters(named), get_args(target))
            target = fill_parameters(target, fill_defaults(given))
```

- **Tried:** yes, on 3.12 and 3.14: the script gives `int` twice, a chain of three gives `int`, the mount reads `int`, and the full suite, ruff, mypy and pyright pass on 3.14
- **Behavior changes:** such a class works
- **Trade-offs:** none
- **Rejected:** none

## Test

In `endpoint/tests/test_generics.py`: `Two[int]` and a chain of three give `int` from `type_argument`, and a component mounted as `-> Two[int]` returns an `int`.

## Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Added the mount, which the hunter missed, with its fix and test; corrected **Callers**; rewrote the question. After adapters.generics-01, its `bind_defaults` may replace `fill_defaults`; nobody has tried that. Low stands: it fails visibly.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. The first commit failed: it ran a component's own __class_getitem__ twice and could lose its model. With the correction no mount that worked before differs, over 3,189 cases. type_argument now gives NoneType for a default of None. A component whose own [] refuses a tuple, with a default naming another parameter, still raises its own error; it never worked. Integrated baseline at 2099786536831f4ac992154c0813c13598f53e7d: 3830 passed, 22 skipped, 2 xfailed on 3.12.10; 3851 passed, 1 skipped, 2 xfailed on 3.14.3; ruff, mypy, pyright and docstrings clean.
