# Module: binding.generics

- Stage: verified
- File: endpoint/src/endpoint/binding/generics.py

## binding.generics-01: A `type` alias declared in a generic class gives plain dictionaries instead of models

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/generics.py:140`, `fill_parameters`
- Files: `endpoint/src/endpoint/adapters/generics.py`, `endpoint/src/endpoint/adapters/fields.py`, `endpoint/src/endpoint/operations/base.py`, `endpoint/tests/test_generics.py`
- Depends: none
- After: none
- Question: Today a `type` alias that names a class's `T` decodes as plain dictionaries, or whatever the server sent, with no error. Open such an alias (a), or leave it and say in the models guide to write `list[T]` out (b)? Under (a) code that works today changes: the same calls give models, so `row["id"]` breaks; data that does not fit the model raises `ResponseValidationError`; and an operation returning such an alias on a component that leaves `T` unfilled raises `DefinitionError`. Recommended: (a). The annotation promises models, and the same annotation written without the alias already behaves so.
- Note: none
- Verdict: confirmed

### Problem

A generic component or model names a type in its body, `type Items = list[T]`, and uses it in an annotation. With `T` filled, the data still arrives as the dictionaries the server sent, with no error.

- **Actual:** `[{'id': 1}]`, and `Page(rows=[{'id': 1}])`.
- **Expected:** `Card` objects, as `list[T]` written out gives. `endpoint/src/endpoint/binding/generics.py:4` says a filled annotation "is what a type checker promises its caller".
- **Who meets it:** an SDK author who shortens a repeated annotation this way. pyright accepts it, mypy refuses it ("All type parameters should be declared"), and no example has one. Silent but unusual, and no caller can be named: low.
- **Why it is worth fixing:** the wrong result is silent, pyright tells the author the value is a model, and the fix is a few lines.

### Evidence

```python
from dataclasses import dataclass
from endpoint import *
from endpoint.testing import MockTransport, Route

@dataclass
class Card: id: int

class Records[T](Resource[T]):
    PATH = "/r"
    type Items = list[T]
    @operation("GET", "/1")
    def plain(self) -> list[T]: ...
    @operation("GET", "/1")
    def aliased(self) -> Items: ...

@dataclass
class Page[T]:
    type Rows = list[T]
    rows: Rows

class Api(Client):
    HOST = "https://api.test"
    @mount()
    def cards(self) -> Records[Card]: ...

api = Api(transport=MockTransport([Route.json("GET", "/r/1", [{"id": 1}])]))
print(api.cards.plain())
print(api.cards.aliased())
print(StdlibAdapter().convert({"rows": [{"id": 1}]}, Page[Card]))
```

```text
[Card(id=1)]
[{'id': 1}]
Page(rows=[{'id': 1}])
```

Python 3.12.10 and 3.14.3 print the same.

### Cause

- `fill_parameters` sees a non-generic alias as an annotation with no origin and no parameters, so it returns it unchanged (`adapters/generics.py:140`).
- `open_parameters` (`binding/generics.py:140`) sees no `T` in it either, so `fill_response` raises nothing.
- `open_alias` (`adapters/fields.py:105`) opens it later, to `list[T]` with a bare `T`, which is decoded as untyped data.

### Context

- **Known as U-04.**
- **Callers:** `fill_response` (`operations/base.py:194`), `declared_types` (`adapters/fields.py:99`, model fields), `type_arguments` and `type_argument`.
- **Same fault elsewhere:** `T | None` behind an alias, an alias inside `list[...]`, an alias of such an alias, a component mounted as `-> Records[Card]` or through a subclass, and a field of a dataclass or a `TypedDict`: all affected. A `TypedDict`'s own fields never reach `fill_parameters`, so they need the second part of the fix. A generic alias (`type Gen[U] = list[U]`, used as `Gen[T]`) is right today. A dataclass or `TypedDict` decoded by Pydantic or msgspec keeps the dictionaries, because the library reads the class itself.
- **Must keep working:** recursive aliases, `type L = list[L]` and `type Tree = T | list[Tree]`. Both behave as before with the sketch.
- **Useful:** `is_alias` and `open_alias` in `adapters/fields.py`; `fields` imports from `generics`, so the check is repeated by type name. adapters.generics-01 and -03 edit the same module.
- **Order with the adapter findings:** they apply together. The new branch goes before `origin = get_origin(annotation)`, adapters.generics-03 changes the last lines of the same function, and `bind_defaults` of -01 does not touch it. adapters.generics-02 fills a response a second time, with the component's own defaults. A second fill opens the inner `Tree` of `type Tree = T | list[Tree]`, which puts `T` back, and the operation then raises "does not fill". Whichever of the two lands second must write `if own:` before that second `fill_parameters` in `operations/base.py`.

### Fix

Open a non-generic alias whose value names a type parameter, in `fill_parameters`, so filling and the unfilled check both see it.

```python
    # adapters/generics.py, before `origin = get_origin(annotation)`
    # A ``type`` alias in a generic class names its parameters out of sight.
    if type(annotation).__name__ == "TypeAliasType":
        # One already opened names itself, as a recursive alias does.
        if annotation in filled or annotation.__type_params__:
            return annotation
        try:
            value = annotation.__value__
        except UNRESOLVED:
            return annotation       # `open_alias` reports it.
        opened = fill_parameters(value, {**filled, annotation: annotation})
        # An alias of such an alias changes here and names no parameter.
        if opened is value and not getattr(value, "__parameters__", ()):
            return annotation
        return opened

    # adapters/fields.py, `declared_types`, first in `if is_typeddict(kind):`
        # A field written as a ``type`` alias is opened, as a dataclass's is.
        hints = {
            name: fill_parameters(hint, {}) for name, hint in hints.items()
        }

    # operations/base.py, only where adapters.generics-02 is in
        if own:
            model = fill_parameters(model, own)
```

- **Tried:** yes, in one scratch copy with binding.generics-02, adapters.generics-01 to -03 and adapters.fields-01. Every alias form above gives `Card`. Suite 3023 passed on 3.12 and 3031 on 3.14; ruff, mypy, pyright (both) and the docstring check clean.
- **Behavior changes:** these annotations give models; an operation on a component with `T` open raises `DefinitionError` for them.
- **Trade-offs:** the alias's own name no longer shows in a decoding error. A recursive alias that names `T` has its outer level filled and keeps its inner levels unfilled.
- **Rejected:** opening it in `open_alias`: by then nothing knows what fills `T`. Testing only `value.__parameters__`: it misses `type More = Items`.

### Test

`endpoint/tests/test_generics.py`: on `Records[Card]`, operations returning `Items`, `list[Items]` and `type More = Items` give models; a generic dataclass and a generic `TypedDict` with an aliased field give models under `StdlibAdapter`; an operation returning `type Tree = T | list[Tree]` on `Records[Card]` still answers, with no `DefinitionError` or `RecursionError`.

### Verified

- Reproduced on 3.12 and 3.14. mypy refuses the alias and pyright accepts it, as said.
- Changed the fix: the author's version missed an alias of an alias and a `TypedDict` field, and, applied with adapters.generics-02, made a recursive alias raise. All three are corrected and were rerun. Added `fields.py` and `operations/base.py` to **Files**, and the costs to the question.
- Applied together with the adapter findings, which the author had not. Recursive aliases without `T`, `type L = list[L]` and `list[int]`, come back unchanged.

## binding.generics-02: `type_argument` returns `Ts` itself instead of raising when nothing filled it

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/binding/generics.py:87`, `type_argument`
- Files: `endpoint/src/endpoint/binding/generics.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

For a class generic in `*Ts`, an instance that was never given a type returns the parameter itself. A caller then passes `Ts` on as a model.

- **Actual:** `Ts`, `Unpack[Ts]` or `*tuple[int, ...]`.
- **Expected:** `DefinitionError`. The docstring says it raises "If nothing fills the parameter", and `binding/generics.py:89` says "Several, or none, are no type to build".
- **Who meets it:** a `*Ts` generic used with `type_argument`, which no example has: low.

### Evidence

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

### Cause

- `type_argument` raises only when `found` is a tuple that does not hold one item (`binding/generics.py:90-94`).
- With nothing recorded, `found` stays the parameter, which is not a tuple. `open_parameters` does not count a `TypeVarTuple`.
- Through `Pair` the tuple holds one item, `Unpack[Ts]`, which is returned as the answer.

### Context

- **Known as U-19.**
- **Callers:** SDK code; none in the package.
- **Same fault elsewhere:** a `**P` class returns `P`. No model can be built from a parameter specification, so it is left.
- **Must keep working:** `Row[int]()` gives `int`; the `TypeVarTuple` cases in `tests/test_adapters.py`.
- **Useful:** `unfilled` builds the error. Import `Unpack` from `typing`.

### Fix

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

### Test

In `endpoint/tests/test_adapters.py`, beside the `type_argument` cases: the first four values raise `DefinitionError`.

### Verified

- Reproduced on 3.12 and 3.14, and with the fix the first four values raise and `Row[int]()` gives `int`.
- Worth fixing although nobody was found to meet it: the returned `Ts`, passed on as a model, decodes to the plain dictionary with no error (`StdlibAdapter().convert({"id": 1}, type_argument(Row(), Row))` gives `{'id': 1}`), the docstring promises a raise, and the fix only moves an existing check out by one level.
- Applied together with binding.generics-01 and the adapter findings: full suite, ruff, mypy, pyright clean on both Pythons. The fix needs `Unpack` added to the `typing` import of `binding/generics.py`.

## binding.generics-03: A generic class whose default is another of its own parameters is not understood

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/binding/generics.py:83`, `type_argument`
- Files: `endpoint/src/endpoint/binding/generics.py`, `endpoint/src/endpoint/binding/__init__.py`, `endpoint/src/endpoint/mounts/declared.py`, `endpoint/tests/test_generics.py`
- Depends: none
- After: adapters.generics-01
- Question: Today `type_argument` and `@mount` raise `DefinitionError` for `Two[int]`. Fill the default (a), which changes only what raised now, or leave it (b), where the user writes both arguments? Recommended: (b), nobody has such a class and the error is clear
- Note: none
- Verdict: confirmed

### Problem

A user writes `class Two[A, B = A](Link[B])` and names it as `Two[int]`.

- **Actual:** `DefinitionError`: it "does not say what fills" the parameter. A mount returning `-> Two[int]` raises too: "mounts Two with A left open".
- **Expected:** `int`, which the default means.
- **Who meets it:** nobody here has such a class. It fails visibly, and `Two[int, int]` works.

### Evidence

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

### Cause

`bind_arguments` pairs `B` with its default, which is `A` itself, and nothing then looks `A` up. `Mount.resolve_child` sees `(int, A)` in `Two[int]` and calls `A` open. A subclass is right already, because `type_arguments` fills such a default.

### Context

- **Callers:** SDK code, such as `examples/pokemon/client.py:94`; none in the package. `binding/generics.py:70` is only the docstring's example
- **Same fault elsewhere:** the mount above (`mounts/declared.py`, the `open_parameters` call in `resolve_child`). adapters.generics-01 is the same kind of default in the adapters
- **Must keep working:** a class whose arguments were never recorded must still be refused
- **Useful:** `fill_parameters`

### Fix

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

### Test

In `endpoint/tests/test_generics.py`: `Two[int]` and a chain of three give `int` from `type_argument`, and a component mounted as `-> Two[int]` returns an `int`.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Added the mount, which the hunter missed, with its fix and test; corrected **Callers**; rewrote the question. After adapters.generics-01, its `bind_defaults` may replace `fill_defaults`; nobody has tried that. Low stands: it fails visibly.

## Checked

- Every problem looked at here became a finding or proved wrong.
