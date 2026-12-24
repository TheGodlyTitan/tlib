# Module: adapters.fields

- Stage: verified
- File: endpoint/src/endpoint/adapters/fields.py

## adapters.fields-01: `open_alias` stops at a `NewType`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/fields.py:87-101`. `open_alias`, lines 87-101
- Files: `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Should an operation that returns a `NewType` of `str` give the raw text, as `-> str` does? Recommended: Yes.
- Note: none

### Problem

This is adapters.structure-E1 (this fault), and it is right. A `NewType` is not a class. `AdapterRegistry` finds no Pydantic or msgspec model behind the name, so it picks `StdlibAdapter`, which returns the plain dictionary typed as the model. A `NewType` of a date or dataclass is returned unbuilt. A response declared as a `NewType` of `bytes` is parsed as JSON and gives a `str`. This finding owns the `open_alias` change that adapters.structure-01 and -02 need.

### Evidence

Same on 3.12 and 3.14:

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

**Shared by every finding in this report:**

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/fields.py:86-102`:

```python

def open_alias(target: Any) -> Any:
    """Return what a ``type`` alias stands for, its arguments filled in.

    An alias of an alias is opened too. Anything else is returned
    unchanged.
    """
    while True:
        origin = get_origin(target)
        if hasattr(origin, "__value__"):
            filled = dict(zip(origin.__type_params__, get_args(target)))
            target = fill_type(origin.__value__, filled)
        elif hasattr(target, "__value__"):
            target = target.__value__
        else:
            return target

```

### Context

- **Callers:** `open_alias` is used at `endpoint/src/endpoint/adapters/libraries.py:73`, `endpoint/src/endpoint/adapters/structure.py:75`, `endpoint/src/endpoint/adapters/structure.py:212`, `endpoint/src/endpoint/adapters/structure.py:214`, `endpoint/src/endpoint/binding/resolve.py:193`, `endpoint/src/endpoint/engine/responses.py:53`, `endpoint/src/endpoint/engine/responses.py:57`, `endpoint/src/endpoint/engine/responses.py:140`. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.structure-E1, below.
- **Related findings:** adapters.structure-01, adapters.structure-02, adapters.fields-02, adapters.structure-07.

**adapters.structure-E1, seen from `adapters.structure`: `open_alias` does not open a `NewType`**

`open_alias` opens `type` aliases and stops at a `NewType`. Every caller then sees something that is not a class. `AdapterRegistry` finds no Pydantic or msgspec model behind the name (`model_libraries` in `adapters/libraries.py` calls `open_alias`), so it picks `StdlibAdapter`, which returns the plain dictionary typed as the model. `build_value` returns the raw value for a `NewType` of a date or dataclass. This is the shared cause of the `NewType` part of adapters.structure-02 and of the `NewType` case in adapters.structure-01.

Verdict: confirmed -- reproduced on 3.12 and 3.14; the change alone passes the full suite, mypy and ruff. It owns the `open_alias` change. An operation returning a `NewType` of `bytes` or `str` now gives the body itself, where it was parsed as JSON before

Same output on Python 3.12 and 3.14:

```python
from datetime import date
from typing import NewType
import pydantic
from endpoint import AdapterRegistry, PydanticAdapter, StdlibAdapter
class Model(pydantic.BaseModel): id: int
Named = NewType("Named", Model)
Day   = NewType("Day", date)
print(repr(AdapterRegistry().decode(b'{"id":1}', Named)), repr(PydanticAdapter().decode(b'{"id":1}', Named)))
print(repr(StdlibAdapter().convert("2026-01-02", Day)))
```
```
{'id': 1} Model(id=1)
'2026-01-02'
```

Tried in a copy, with `NewType` imported from `typing`, in the loop of `open_alias` before its `else`:

```python
        elif isinstance(target, NewType):
            target = target.__supertype__
```

The registry then gives `Model(id=1)` and the date is built. The full suite, the example tests, mypy and ruff passed with it, together with the other fixes in this report. `open_alias` is also used by `binding/resolve.py` and `engine/responses.py`, so a `NewType` of `bytes` or `str` would act there like the type it names. That effect was not tested on its own.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.fields-01 before or with adapters.structure-01, then -06. In the combined loop the `NewType` branch comes first.

**The verifier's correction. It wins over the first proposal below:**

Severity only. It still must land before or with adapters.structure-01, which is medium and whose `NewType` id case (`CardId | Card`) needs it. It owns the `open_alias` change of adapters.structure-E1 (this fault) and the `NewType` part of adapters.structure-02. Checked together with adapters.structure-01: full tests pass. With adapters.fields-02 applied, the branch cannot go before `return target` as the Fix says: put it first in the loop, before `alias = ...`, and end it with `continue`.

**First proposal:**

Import `NewType` from `typing`, and in the loop of `open_alias`, before its `else`. Say so in the docstring.

```python
        elif isinstance(target, NewType):
            target = target.__supertype__
```
If adapters.fields-02 is applied, this branch goes before its `return target`.

**Trade-offs and behavior changes:**

`open_alias` is also used by `binding/resolve.py` and `engine/responses.py`, so a `NewType` now acts like the type it names there too. One result that works today changes: `-> Txt`, with `Txt = NewType("Txt", str)` and a JSON body `"abc"`, gives `'abc'` now and `'"abc"'` after, because `-> str` means the raw text. `-> Raw` gives `b'"abc"'`, which is what its type says. The owner should decide on the `str` case. A `NewType` of a dataclass used as a parameter is refused the same way before and after. Time for 10,000 objects of ten fields: 346 ms before; 357, 361 and 375 ms after (3 to 8%, noisy), because each value that is not an alias now meets one more `isinstance`. adapters.structure-07 keeps plain scalars out of this path.

### Test

`build("2026-01-02", NewType("Day", date)) == date(2026, 1, 2)`, and the registry with a `NewType` of a Pydantic model. Both fail on the snapshot and pass with the fix.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14 and the fix passes on both; no example, doc or test uses `NewType`, so low by brief.md's caller rule Severity was medium when first reported.

## adapters.fields-02: Some annotations that cannot be resolved escape raw, or pass unchecked

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/fields.py:93-101`, `endpoint/src/endpoint/adapters/fields.py:64`. `open_alias`, lines 93-101; `declared_types`, line 64
- Files: `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`DefinitionError` is promised for an annotation that cannot be resolved. Three cases break this. (1) A `type` alias that names a `TYPE_CHECKING` import raises a bare `NameError`, as a response and as a field. `check_operations` raises it too. (2) `declared_types` catches only `NameError`, so a dotted name that does not exist raises `AttributeError`, and a bad string raises `SyntaxError`. `binding/hints.py` already lists all of these as `UNRESOLVED`. (3) An alias whose value raises `AttributeError` is silently returned as it is, because `hasattr` swallows the error. The response is then not checked at all.

### Evidence

Same on 3.12 and 3.14:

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

**Shared by every finding in this report:**

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/fields.py:63-65`:

```python
        hints = get_type_hints(kind, localns=known)
    except NameError as exc:
        raise DefinitionError(
```

`endpoint/src/endpoint/adapters/fields.py:92-102`:

```python
    """
    while True:
        origin = get_origin(target)
        if hasattr(origin, "__value__"):
            filled = dict(zip(origin.__type_params__, get_args(target)))
            target = fill_type(origin.__value__, filled)
        elif hasattr(target, "__value__"):
            target = target.__value__
        else:
            return target

```

### Context

- **Callers:** `open_alias` is used at `endpoint/src/endpoint/adapters/libraries.py:73`, `endpoint/src/endpoint/adapters/structure.py:75`, `endpoint/src/endpoint/adapters/structure.py:212`, `endpoint/src/endpoint/adapters/structure.py:214`, `endpoint/src/endpoint/binding/resolve.py:193`, `endpoint/src/endpoint/engine/responses.py:53`, `endpoint/src/endpoint/engine/responses.py:57`, `endpoint/src/endpoint/engine/responses.py:140`; `declared_types` is used at `endpoint/src/endpoint/adapters/fields.py:43`, `endpoint/src/endpoint/adapters/structure.py:217`. Found by searching for the name.

### Fix

The alias is told apart by its class name, so that `hasattr` does not read the value. A check on `type(target).__value__` is not enough: `typing_extensions.TypeAliasType` sets `__value__` on the instance.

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

**Trade-offs and behavior changes:**

For a parameter annotated with such an alias, the message is now "type alias Lazy cannot be resolved at runtime: ..." and no longer names the operation and parameter ("'O.f' annotates 'ids' with a type alias ..."). The class is still `DefinitionError`. The cause is that `resolve.names_options` calls `open_alias` first and catches only `UNRESOLVED`. An object that only has a `__value__` attribute is no longer opened; `typing` and `typing_extensions` aliases both still are. Time for 10,000 objects: 346-347 ms before, 356-362 ms after (about 3%).

### Test

The `Lazy` alias as response and as field, and `Dotted`, raise `DefinitionError`.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- all four outputs and `check_operations` reproduced on 3.12 and 3.14; fix and test pass on both. Only the class name of a parameter's error message changes place, as the trade-off says

## adapters.fields-03: A `*Ts` parameter takes only its first argument

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/fields.py:40`, `endpoint/src/endpoint/adapters/fields.py:96`, `endpoint/src/endpoint/adapters/fields.py:111`. `member_types`, line 40; `open_alias`, line 96; `fill_type`, line 111
- Files: `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Arguments are paired with parameters by `zip`, so `*Ts` gets one. `Row[int, str]` with a field `tuple[*Ts]` becomes `tuple[int]`, and a valid response is refused. A bare `Row` becomes `tuple[Any]` and refuses two items too. A generic alias does the same. No example uses variadic generics.

### Evidence

Same on 3.12 and 3.14:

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

**Shared by every finding in this report:**

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/fields.py:39-41`:

```python
    """
    filled = dict(zip(getattr(kind, "__parameters__", ()), get_args(target)))
    return {
```

`endpoint/src/endpoint/adapters/fields.py:95-97`:

```python
        if hasattr(origin, "__value__"):
            filled = dict(zip(origin.__type_params__, get_args(target)))
            target = fill_type(origin.__value__, filled)
```

`endpoint/src/endpoint/adapters/fields.py:110-112`:

```python
        return hint
    return hint[tuple(filled.get(name, Any) for name in parameters)]

```

### Context

- **Callers:** `member_types` is used at `endpoint/src/endpoint/adapters/fields.py:76`, `endpoint/src/endpoint/adapters/structure.py:99`, `endpoint/src/endpoint/adapters/structure.py:129`; `open_alias` is used at `endpoint/src/endpoint/adapters/libraries.py:73`, `endpoint/src/endpoint/adapters/structure.py:75`, `endpoint/src/endpoint/adapters/structure.py:212`, `endpoint/src/endpoint/adapters/structure.py:214`, `endpoint/src/endpoint/binding/resolve.py:193`, `endpoint/src/endpoint/engine/responses.py:53`, `endpoint/src/endpoint/engine/responses.py:57`, `endpoint/src/endpoint/engine/responses.py:140`. Found by searching for the name.
- **Related findings:** adapters.fields-04, adapters.generics-05.

### Fix

**The verifier's correction. It wins over the first proposal below:**

In `fill_type`, do not fill a `*Ts` nothing gives; `Unpack` is then not needed. `bind_arguments` is as written. Alone this passes the full tests on 3.12 and 3.14:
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

**First proposal:**

Import `TypeVarTuple` and `Unpack` from `typing`. Use `bind_arguments` in place of both `dict(zip(...))` calls.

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
A dataclass that extends `Row[int, str]` needs adapters.fields-E1 (now adapters.generics-05) as well.

**Trade-offs and behavior changes:**

About 20 lines for a rare kind of model. `Row[()]` reads as a bare `Row`. Time unchanged (346-389 ms against 346-347 ms, the last run noisy); the new code runs only for generic hints.

### Test

`Row[int, str]`, a bare `Row`, and `type Many[A, *Ts] = tuple[A, *Ts]` with three items.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- the refusals reproduce on 3.12 and 3.14, but the fix as written still refuses two items for a bare `Row`: `tuple[Unpack[tuple[Any, ...]]]` has one member

## adapters.fields-04: A type parameter's default is ignored unless the class is subclassed

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/fields.py:107`, `endpoint/src/endpoint/adapters/fields.py:111`, `endpoint/src/endpoint/adapters/fields.py:99`, `endpoint/src/endpoint/adapters/fields.py:40`. `fill_type`, lines 107 and 111; `open_alias`, line 99; `member_types`, line 40
- Files: `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`generics.type_arguments` says a parameter nothing fills takes its default. `fill_type` gives it `Any`, and a bare alias is not filled at all. So with `class Page[T = Card]`, a subclass of `Page` builds a `Card`, but `Page` itself, a `page: Page` field and a bare alias return raw dictionaries. Defaults need Python 3.13, or `typing_extensions.TypeVar`. No example uses them.

### Evidence

Python 3.14:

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

**Shared by every finding in this report:**

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/fields.py:39-41`:

```python
    """
    filled = dict(zip(getattr(kind, "__parameters__", ()), get_args(target)))
    return {
```

`endpoint/src/endpoint/adapters/fields.py:98-100`:

```python
        elif hasattr(target, "__value__"):
            target = target.__value__
        else:
```

`endpoint/src/endpoint/adapters/fields.py:106-112`:

```python
    if isinstance(hint, TypeVar):
        return filled.get(hint, Any)
    parameters = getattr(hint, "__parameters__", ())
    if not parameters or isinstance(hint, type):
        return hint
    return hint[tuple(filled.get(name, Any) for name in parameters)]

```

### Context

- **Callers:** `fill_type` is used at `endpoint/src/endpoint/adapters/fields.py:42`, `endpoint/src/endpoint/adapters/fields.py:97`; `open_alias` is used at `endpoint/src/endpoint/adapters/libraries.py:73`, `endpoint/src/endpoint/adapters/structure.py:75`, `endpoint/src/endpoint/adapters/structure.py:212`, `endpoint/src/endpoint/adapters/structure.py:214`, `endpoint/src/endpoint/binding/resolve.py:193`, `endpoint/src/endpoint/engine/responses.py:53`, `endpoint/src/endpoint/engine/responses.py:57`, `endpoint/src/endpoint/engine/responses.py:140`. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.generics-E1, below.
- **Related findings:** adapters.generics-03, adapters.fields-02, adapters.fields-03.

**adapters.generics-E1, seen from `adapters.generics`: A generic dataclass used bare ignores its parameter default**

`member_types` fills parameters only from `get_args(target)`, and `fill_type` turns the rest into `Any`. For `@dataclass class Page[D = Card]: item: D`, a response declared `-> Page` leaves `item` as a dict (Python 3.13+). A subclass `class Q(Page)` does build `Card`.

Verdict: confirmed -- covered by adapters.fields-04, which reproduces it and fixes it

Python 3.14: `StdlibAdapter().convert({"item": {"id": 1}}, Page)` gives `Page(item={'id': 1})`; with `Q` it gives `Q(item=Card(id=1))`.

### Fix

Import `has_default` from `.generics`.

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

**Trade-offs and behavior changes:**

A bare `Page` with a default is now checked, so data that does not fit the default raises where it passed. A bare generic alias now has `Any` where it had a `TypeVar`; the walk treats both alike. With adapters.fields-03, `argument_for` must be used for its non-variadic names. Time unchanged (342-365 ms against 346-347 ms).

### Test

The three builds above give a `Card` (skip below 3.13).

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.14; fix and test pass on 3.14, and 3.12 skips the test. Covers adapters.generics-E1 (this fault). A class mounted or subscripted is adapters.generics-03, a different change

## adapters.fields-05: Every object fills every field's type, even for a class with no parameters

- Severity: low
- Type: performance
- Where: `endpoint/src/endpoint/adapters/fields.py:40-44`. `member_types`, lines 40-44
- Files: `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.fields-06
- Status: open
- Question: none
- Note: none

### Problem

`member_types` runs for every dataclass and `TypedDict` object decoded. It calls `fill_type` for each field, although a class with no type parameters and no generic base has nothing to fill.

### Evidence

10,000 dataclasses of ten fields, best of 7, three alternating runs each:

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

**Shared by every finding in this report:**

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/fields.py:39-45`:

```python
    """
    filled = dict(zip(getattr(kind, "__parameters__", ()), get_args(target)))
    return {
        name: fill_type(hint, filled)
        for name, hint in declared_types(kind).items()
    }

```

### Context

- **Callers:** `member_types` is used at `endpoint/src/endpoint/adapters/fields.py:76`, `endpoint/src/endpoint/adapters/structure.py:99`, `endpoint/src/endpoint/adapters/structure.py:129`. Found by searching for the name.
- **Related findings:** adapters.fields-04.

### Fix

```python
    parameters = getattr(kind, "__parameters__", ())
    if not parameters and not getattr(kind, "__orig_bases__", None):
        return dict(declared_types(kind))
    filled = dict(zip(parameters, get_args(target)))
```

**Trade-offs and behavior changes:**

Three more lines for about 10% on large responses. A field written as a bare generic alias stays the alias where it became `Alias[Any]`; the walk treats both alike. With adapters.fields-04 this still holds, since a class with no parameters and no generic base has no default to apply.

### Test

None needed; behavior does not change.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- measured, best of 25, three alternating runs: 343-355 ms before, 302-306 ms after on 3.12 and 3.14; full tests pass

## adapters.fields-06: Nothing checks that a dataclass can name a class declared in its own body

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/fields.py:62`. `declared_types`, line 62
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`localns` is passed only for a `TypedDict`. For a dataclass it must stay `None`, or `get_type_hints` no longer reads the class's own names, and `kind: "Kind"` with a nested `Enum` stops resolving. Nested enums are common in models. Passing `localns` to every class leaves the suite passing.

### Evidence

Mutation 8 below: `1603 passed, 1 skipped`. On that copy the test below raises `DefinitionError: ... name 'Kind' is not defined`.

**Shared by every finding in this report:**

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 8 | 62 | `localns` for dataclasses too | all of `tests` | survived | adapters.fields-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/fields.py:61-63`:

```python
        # A TypedDict's MRO leaves out its bases, whose parameters it names.
        known = inherited_parameters(kind) if is_typeddict(kind) else None
        hints = get_type_hints(kind, localns=known)
```

### Context

- **Callers:** `declared_types` is used at `endpoint/src/endpoint/adapters/fields.py:43`, `endpoint/src/endpoint/adapters/structure.py:217`. Found by searching for the name.

### Fix

Add the test. No source change.

**Trade-offs and behavior changes:**

None. It passes on the snapshot on 3.12 and 3.14.

### Test

```python
def test_a_dataclass_names_a_class_of_its_own():
    @dataclass
    class Owner:
        class Kind(Enum):
            A = "a"
        kind: "Kind"

    assert StdlibAdapter().convert({"kind": "a"}, Owner).kind is Owner.Kind.A
```

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- mutant 8 passes the full `tests` folder and fails the proposed test, which passes unchanged on 3.12 and 3.14

## Considered

- **adapters.structure-E1 (now adapters.fields-01)** is right. It is adapters.fields-01.
- **`member_types` fills an unfilled parameter with `Any`** while `generics.fill_parameters` leaves it. They answer different questions, and `binding/generics.py` needs the parameter left open.
- **`declared_types` returns a cached dictionary.** No caller changes it.
- **A field named like its type** (`date: date | None = None`) resolves correctly on 3.12 and 3.14.
- **`type A = A` would loop for ever.** It is a circular declaration that type checkers reject.
- **A quoted name inside an alias value** (`type Q = list["Card"]`) is returned unbuilt. An alias value is read lazily, so the quotes are never needed.
- **`fill_type` is in `__all__` but used only here.** It costs nothing.
- **`open_alias` is not about fields.** Moving it would only change internal imports.

Every mutation tried is in `../original/modules/adapters.fields.md`.

## Minor

- none

## Unproven

- none
