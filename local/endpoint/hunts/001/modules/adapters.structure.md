# Module: adapters.structure

- Stage: verified
- File: endpoint/src/endpoint/adapters/structure.py

## adapters.structure-01: A union does not look behind an alias, `NewType` or `Annotated`

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:164-180`, `endpoint/src/endpoint/adapters/structure.py:210`. `build_union`, lines 164-180; `known_keys`, line 210
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.fields-01
- Status: open
- Question: none
- Note: none

### Problem

The docstring promises that `str | Card` does not accept a mapping as a string. That check is `member in SCALARS`, so it only sees the bare class. If the string has a name, as in `CardId | Card`, the object is returned as a raw dictionary typed as a model. This is the usual "id or expanded object" field. In the same way, a union behind an alias is not ranked, so the fix for I-040 does not reach it and data is lost. A dataclass field written `Annotated[str, ...] | Card` is safe, because `get_type_hints` strips it. The same type given as the response is not.

### Evidence

```python
type Id = str
type Maybe = str | None
type Pet = Cat | Dog
CardId = NewType("CardId", str)
for target in (str | Card, Id | Card, CardId | Card, Annotated[str, "x"] | Card, Maybe | Card):
    print(build({"id": 1}, target))
print(build([1], Card | Id))
print(build({"wing": 2}, Pet | Bird))
print(build({"bark": 2}, Bird | Pet))
```
```
Card(id=1)            <- only the bare str is right
{'id': 1}
{'id': 1}
{'id': 1}
{'id': 1}
[1]
Cat(name='', meow=0)  <- expected Bird(wing=2)
Bird(name='', wing=0) <- expected Dog(bark=2)
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:163-181`:

```python
    """
    if value is None and NoneType in members:
        return None
    others = [member for member in members if member is not NoneType]
    if len(others) == 1:
        return build_value(value, others[0], at)

    reasons: list[str] = []
    for member in rank_members(value, others):
        if member in SCALARS:
            accepted = (int, float) if member is float else member
            if isinstance(value, accepted):
                return value
            continue
        try:
            return build_value(value, member, at)
        except Mismatch as exc:
            reasons.append(str(exc))

```

`endpoint/src/endpoint/adapters/structure.py:209-211`:

```python

def known_keys(member: Any) -> frozenset[str] | None:
    """Return the wire keys a record type names, or `None` for another."""
```

### Context

- **Callers:** `build_union` is used at `endpoint/src/endpoint/adapters/structure.py:83`; `known_keys` is used at `endpoint/src/endpoint/adapters/structure.py:197`. Found by searching for the name.
- **Related findings:** adapters.structure-07.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.fields-01 before or with adapters.structure-01, then -06. In the combined loop the `NewType` branch comes first.

**The verifier's correction. It wins over the first proposal below:**

Opening members on the first line also runs for every `str | None` field. The benchmark of adapters.structure-07 went from 342-365 ms to 407-437 ms. Open them only when several members are left; the time is then unchanged (356-376 ms against 359-364 ms), with the same results:
```python
    if value is None and NoneType in members:
        return None
    others = [member for member in members if member is not NoneType]
    if len(others) == 1:
        return build_value(value, others[0], at)

    others = open_members(others)
    if value is None and NoneType in others:
        return None
```
`open_members` then takes `Iterable[Any]` (import it from `collections.abc`), returns `list[Any]`, and ends with `return opened`. The `CardId` case also needs adapters.structure-E1 (now adapters.fields-01). Dropping the loop in `known_keys` belongs here.

**First proposal:**

Open the members once, first thing in `build_union`. `known_keys` then no longer needs its own opening loop. Opening a `NewType` needs -02.

```python
# first line of build_union
members = open_members(members)

def open_members(members: tuple[Any, ...]) -> tuple[Any, ...]:
    """Return a union's members, those behind an alias or a note included."""
    opened: list[Any] = []
    for member in members:
        member = open_alias(member)
        while get_origin(member) is Annotated:
            member = open_alias(get_args(member)[0])
        if get_origin(member) in (Union, UnionType):
            opened.extend(open_members(get_args(member)))
        else:
            opened.append(member)
    return tuple(opened)
```

**Trade-offs and behavior changes:**

No name changes. A union that returned a raw dictionary now builds the model or raises. A union whose members are lists, such as `list[Cat] | list[Dog]`, still takes the first list; see "Considered and kept".

### Test

`build({"id": 1}, text | Card) == Card(1)` for each of the four named strings, and `build({"wing": 2}, Pet | Bird) == Bird(wing=2)`.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- every output reproduced; the fix as written slows ordinary objects, so it must open the members later

## adapters.structure-02: `NewType` and `Final` types are returned unbuilt

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:80`, `endpoint/src/endpoint/adapters/structure.py:94-95`, `endpoint/src/endpoint/adapters/fields.py:87`. `build_value`, lines 80 and 94-95; the opening belongs in `open_alias`, `adapters/fields.py` line 87
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.fields-01
- Status: open
- Question: none
- Note: none

### Problem

A `NewType` is not a class, so it reaches `if not isinstance(kind, type): return value`. `NewType("Day", date)` gives text and `NewType("Main", Card)` gives a dictionary, with no error. A dataclass field marked `Final[date]` does the same. The module says only scalars are returned as they came. `AdapterRegistry` is hit too: it sends a `NewType` of a Pydantic model to `StdlibAdapter`, which returns the dictionary.

### Evidence

```python
Day  = NewType("Day", date)
Main = NewType("Main", Card)
@dataclass
class Row: day: Day; cards: list[Main]; sent: Final[date]
print(build({"day": "2026-01-02", "cards": [{"id": 1}], "sent": "2026-01-02"}, Row))

import pydantic
from endpoint import AdapterRegistry, PydanticAdapter
class Model(pydantic.BaseModel): id: int
Named = NewType("Named", Model)
print(repr(AdapterRegistry().decode(b'{"id":1}', Named)), repr(PydanticAdapter().decode(b'{"id":1}', Named)))
```
```
Row(day='2026-01-02', cards=[{'id': 1}], sent='2026-01-02')
{'id': 1} Model(id=1)
```

`tests/test_adapters.py` covers only `NewType("Number", int)`, where returning the value is right.

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:79-81`:

```python
        return value
    if origin in (Annotated, Required, NotRequired):
        return build_value(value, get_args(target)[0], at)
```

`endpoint/src/endpoint/adapters/structure.py:93-96`:

```python
    kind = origin or target
    if not isinstance(kind, type):
        return value
    if is_dataclass(kind):
```

`endpoint/src/endpoint/adapters/fields.py:86-88`:

```python

def open_alias(target: Any) -> Any:
    """Return what a ``type`` alias stands for, its arguments filled in.
```

### Context

- **Callers:** `build_value` is used at `endpoint/src/endpoint/adapters/stdlib.py:46`, `endpoint/src/endpoint/adapters/structure.py:81`, `endpoint/src/endpoint/adapters/structure.py:168`, `endpoint/src/endpoint/adapters/structure.py:178`; `open_alias` is used at `endpoint/src/endpoint/adapters/libraries.py:73`, `endpoint/src/endpoint/adapters/structure.py:75`, `endpoint/src/endpoint/adapters/structure.py:212`, `endpoint/src/endpoint/adapters/structure.py:214`, `endpoint/src/endpoint/binding/resolve.py:193`, `endpoint/src/endpoint/engine/responses.py:53`, `endpoint/src/endpoint/engine/responses.py:57`, `endpoint/src/endpoint/engine/responses.py:140`. Found by searching for the name.
- **Related findings:** adapters.structure-09.

### Fix

**The verifier's correction. It wins over the first proposal below:**

The `NewType` part, its evidence and its `open_alias` change are fixed by adapters.structure-E1 (now adapters.fields-01). This finding keeps `Final` only: severity low. Its change is `if origin in (Annotated, Final, Required, NotRequired):` and the import; adapters.structure-09 then removes the last two names. Neither the examples nor the docs use `Final` on a field.

**First proposal:**

In `open_alias`, which the registry also uses:

```python
        elif isinstance(target, NewType):
            target = target.__supertype__
```

In `build_value`: `if origin in (Annotated, Final):` (see -09 for the two names this drops).

**Trade-offs and behavior changes:**

`open_alias` is exported from `endpoint.adapters` and is also used by `binding/resolve.py` and `engine/responses.py`. There a `NewType` of `bytes` or `str` would now act like the type it names. Update its docstring. To keep the change inside this module, open the `NewType` in `build_value` and `open_members` instead, but then the registry stays wrong.

### Test

`build("2026-01-02", Day) == date(2026, 1, 2)`; a dataclass with a `Final[date]` field; the registry with a `NewType` of a Pydantic model.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced, but the `NewType` part belongs to adapters.fields; only `Final` is left, which is rare Severity was medium when first reported.

## adapters.structure-03: Some containers are returned unbuilt or as the wrong type

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:109`, `endpoint/src/endpoint/adapters/structure.py:248-249`. `build_value`, line 109; `build_items`, lines 248-249
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? Recommended: Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises.
- Note: none

### Problem

`Iterable` is not a `Collection`, so `Iterable[Card]` reaches `build_scalar`. A list is an instance of `Iterable`, so it comes back with its members unbuilt. `Sequence[Card]` works, so nothing warns the author. Also, any collection that is not exactly `tuple`, `set` or `frozenset` becomes a plain list: `collections.abc.Set[int]` keeps duplicates and has no set operations, and `deque` and `NamedTuple` types get a list.

### Evidence

```python
from collections import deque
class Point(NamedTuple): x: int; day: date
print(build([{"id": 1}], Iterable[Card]))
print(build([1, 1], Set[int]))
print(build([1], deque[int]))
print(build([1, "2026-01-02"], Point))
```
```
[{'id': 1}]
[1, 1]
[1]
[1, '2026-01-02']
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:108-110`:

```python
        return build_mapping(value, get_args(target), at)
    if issubclass(kind, Collection) and not issubclass(kind, (str, bytes)):
        return build_items(value, kind, get_args(target), at)
```

`endpoint/src/endpoint/adapters/structure.py:247-250`:

```python
    ]
    if kind not in (tuple, set, frozenset):
        return built
    try:
```

### Context

- **Callers:** `build_value` is used at `endpoint/src/endpoint/adapters/stdlib.py:46`, `endpoint/src/endpoint/adapters/structure.py:81`, `endpoint/src/endpoint/adapters/structure.py:168`, `endpoint/src/endpoint/adapters/structure.py:178`; `build_items` is used at `endpoint/src/endpoint/adapters/structure.py:110`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity low: the default annotation is `list`, `Sequence` and `Collection` already work, and no example or guide uses these types. The fix must also refuse a `NamedTuple`. As written, a named tuple with one required field and defaults takes the whole list: `class P(NamedTuple): x: int; y: int = 0` with `[1, 2]` gives `P(x=[1, 2], y=0)`, where today it gives `[1, 2]`. Add as the first lines of `build_items`:
```python
if issubclass(kind, tuple) and hasattr(kind, "_fields"):
    raise DefinitionError(
        f"StdlibAdapter cannot build the named tuple {kind.__name__}; "
        f"use a dataclass or tuple[...]",
    )
```
A `NamedTuple` response that arrives as a plain list today then raises, so this part is for the owner to decide. `Iterable[str]` also stops accepting a string or an object, which is right.

**First proposal:**

```python
# build_value
listed = issubclass(kind, Collection) or kind is Iterable
if listed and not issubclass(kind, (str, bytes)):
    return build_items(value, kind, get_args(target), at)

# build_items, in place of `if kind not in (tuple, set, frozenset)`
if issubclass(list, kind):
    return built
if issubclass(set, kind):
    kind = set
```

The result: `[Card(id=1)]`, `{1}`, `deque([1])`, and a `ResponseValidationError` for `Point`.

**Trade-offs and behavior changes:**

A `NamedTuple` of two or more required fields is now refused instead of silently being a list. One with a single field would hold the whole list in it, so a clear `DefinitionError` for `NamedTuple` would be better if anyone uses them. Neither type is listed as supported in `docs/guides/models.md`.

### Test

`Iterable[Card]` builds cards; `Set[int]` gives a set; a `NamedTuple` does not give a list.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced, but rare, and the fix turns some named tuples into wrong data Severity was medium when first reported.

## adapters.structure-04: Mapping keys are never built

- Severity: medium
- Type: contract
- Where: `endpoint/src/endpoint/adapters/structure.py:256-263`. `build_mapping`, lines 256-263
- Files: `endpoint/src/endpoint/adapters/structure.py`
- Depends: none
- Status: open
- Question: Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? Recommended: Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises.
- Note: none

### Problem

`dict[date, int]`, `dict[UUID, Card]` and `dict[Size, Card]` keep text keys. A lookup by the declared key raises `KeyError`, though type checkers accept it. The documented limit is about simple values (`str`, `int`), but dates, enums and UUIDs are built everywhere else. The docstring says "every value built" and no guide mentions keys. `PydanticAdapter` and `MsgspecAdapter` both build them.

### Evidence

```python
class Size(Enum): SMALL = "s"
print(build({"2026-01-02": 1}, dict[date, int]), build({"s": 1}, dict[Size, int]))
from endpoint import PydanticAdapter, MsgspecAdapter
for adapter in (PydanticAdapter, MsgspecAdapter):
    print(adapter().decode(b'{"2026-01-02": 1}', dict[date, int]))
```
```
{'2026-01-02': 1} {'s': 1}
{datetime.date(2026, 1, 2): 1}
{datetime.date(2026, 1, 2): 1}
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:255-264`:

```python

def build_mapping(value: Any, members: tuple[Any, ...], at: str) -> Any:
    """Return a dictionary with every value built."""
    source = expect_mapping(value, at)
    member = members[1] if len(members) == 2 else Any
    return {
        key: build_value(item, member, f"{at}.{key}")
        for key, item in source.items()
    }

```

### Context

- **Callers:** `build_mapping` is used at `endpoint/src/endpoint/adapters/structure.py:108`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

JSON keys are always text, so a key type with number values can never match: `dict[Literal[1, 2], X]` and `dict[NumberEnum, X]` return text keys today and would raise `ResponseValidationError` for `{"1": ...}`. `PydanticAdapter` refuses both too; `MsgspecAdapter` reads them. Add this to the trade-off. The code is right as written. Because it changes what a response accepts, it needs the owner's decision.

**First proposal:**

```python
named, member = members if len(members) == 2 else (Any, Any)
return {
    build_value(key, named, f"{at}.{key}"):
        build_value(item, member, f"{at}.{key}")
    for key, item in source.items()
}
```

**Trade-offs and behavior changes:**

`int` keys stay text, as `int` values do. Stricter in two cases: `dict[Literal["a"], X]` refuses other keys, and `dict[int | float, X]` refuses text keys. `StdlibAdapter.encode` cannot write enum or date keys (`json` only calls its hook for values), so such a dictionary cannot be sent back unchanged. If this is not wanted, document it instead.

### Test

`build({"s": 1}, dict[Size, int]) == {Size.SMALL: 1}`, and the same with `date`.

### Verified

revised -- reproduced, and Pydantic and msgspec do build keys; the trade-off misses calls that work today and would fail

## adapters.structure-05: Ordinary errors from `__post_init__` escape raw

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:148`. `build_dataclass`, line 148
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

I-038 was fixed for `TypeError` only. This adapter does not check scalars, so `__post_init__` is where a wrong scalar shows up, often as another error. `Decimal("n/a")` raises `InvalidOperation`, which is an `ArithmeticError`. `None.strip()` raises `AttributeError`. A table lookup raises `KeyError`. A caller catching `EndpointError` misses them all, and in a union the next member is not tried. `build_scalar`, in the same module, already catches `ArithmeticError`.

### Evidence

```python
from endpoint import EndpointError
@dataclass
class Price:
    amount: str
    def __post_init__(self): self.amount = Decimal(self.amount.strip())
for sent in ("n/a", None):
    try: build({"amount": sent}, Price)
    except Exception as exc: print(type(exc).__name__, isinstance(exc, EndpointError))
```
```
InvalidOperation False
AttributeError False
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:147-149`:

```python
        made = kind(**built)
    except (ValueError, TypeError) as exc:
        raise Mismatch(f"{at}: {kind.__name__} refused it: {exc}") from exc
```

### Context

- **Callers:** `build_dataclass` is used at `endpoint/src/endpoint/adapters/structure.py:97`. Found by searching for the name.

### Fix

```python
REFUSALS = (ValueError, TypeError, ArithmeticError, AttributeError, LookupError)
"""What a model raises when it cannot take the values it is given."""

    except REFUSALS as exc:
```

Update the docstring's `Raises`. Not `except Exception`: that would also take the `RecursionError` that `StdlibAdapter.convert` reports as nesting too deeply.

**Trade-offs and behavior changes:**

A real mistake inside `__post_init__` is reported as a validation error. The original stays as `__cause__`. `TypeError` already behaves so.

### Test

`Price` with `"n/a"` and `None` raises `ResponseValidationError` matching "Price refused it".

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- all three errors escape on 3.12 and 3.14, and the fix turns each into a `ResponseValidationError` with its cause kept

## adapters.structure-06: Nested tagged unions take exponential time on valid data

- Severity: medium
- Type: performance
- Where: `endpoint/src/endpoint/adapters/structure.py:171-180`, `endpoint/src/endpoint/adapters/structure.py:133`. `build_union`, lines 171-180, with `build_dataclass`, line 133
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.structure-01
- Status: open
- Question: none
- Note: none

### Problem

For `Add | Mul`, each with a `Literal` tag, the wrong member is found only when its tag is read. If the tag is declared after a recursive field, the whole subtree is built first, thrown away, and built again for the right member. That doubles at every level. A valid response of a few hundred bytes can hang the client, and the server chooses the depth. A tag declared first avoids it for dataclasses. For a `TypedDict` the order of keys in the response decides, so the author cannot avoid it.

### Evidence

```python
import time
@dataclass
class Add: left: "Add | Mul | int"; op: Literal["add"]
@dataclass
class Mul: left: "Add | Mul | int"; op: Literal["mul"]
for depth in (12, 14, 16, 18):
    value = 1
    for _ in range(depth): value = {"left": value, "op": "mul"}
    start = time.perf_counter(); build(value, Add | Mul)
    print(depth, round(time.perf_counter() - start, 3))
```
```
snapshot: 12 0.163 | 14 0.654 | 16 5.082 | 18 14.642   (seconds)
fixed:    12 0.001 | 14 0.001 | 16 0.001 | 18 0.001
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:132-134`:

```python

    for spec in fields(kind):
        if not spec.init:
```

`endpoint/src/endpoint/adapters/structure.py:170-181`:

```python
    reasons: list[str] = []
    for member in rank_members(value, others):
        if member in SCALARS:
            accepted = (int, float) if member is float else member
            if isinstance(value, accepted):
                return value
            continue
        try:
            return build_value(value, member, at)
        except Mismatch as exc:
            reasons.append(str(exc))

```

### Context

- **Callers:** `build_union` is used at `endpoint/src/endpoint/adapters/structure.py:83`; `build_dataclass` is used at `endpoint/src/endpoint/adapters/structure.py:97`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.fields-01 before or with adapters.structure-01, then -06. In the combined loop the `NewType` branch comes first.

**The verifier's correction. It wins over the first proposal below:**

Medium holds, and the case is wider than shown: the cost grows with the number of members, not only by two. Five members with the tag last take 0.7 s at depth 6. The fix must be applied on the corrected adapters.structure-01. Missing trade-off: `wire_types` resolves the annotations of every dataclass in the union, not only of the one built. `A | B`, where `B` has a field type imported only under `TYPE_CHECKING`, builds an `A` today and would raise `DefinitionError`. A `TypedDict` member already does that, and `B` could never be built, so this is acceptable but must be in the changelog.

**First proposal:**

Check the tags before building a member. Apply with -01, which has already opened the members. `known_keys` becomes `wire_types`, which returns the types with the keys:

```python
# build_union, just before `try:`
wrong = wrong_tag(value, member)
if wrong is not None:
    reasons.append(f"{at}.{wrong}: not the value {member} needs")
    continue

def wrong_tag(value: Any, member: Any) -> str | None:
    """Return the key whose `Literal` type rules a record out, if any."""
    types = wire_types(member) if isinstance(value, Mapping) else None
    for name, hint in (types or {}).items():
        if get_origin(hint) is Literal and name in value:
            if value[name] not in get_args(hint):
                return name
    return None

def wire_types(member: Any) -> Mapping[str, Any] | None:
    """Return a record type's fields by wire key, or `None` for another."""
    kind = get_origin(member) or member
    if is_typeddict(kind):
        return declared_types(kind)
    if isinstance(kind, type) and is_dataclass(kind):
        types = declared_types(kind)
        return {
            wire_name(spec): types[spec.name]
            for spec in fields(kind) if spec.init
        }
    return None
```

`rank_members` calls `wire_types(member)` and counts `len(value.keys() & keys.keys())`.

**Trade-offs and behavior changes:**

The error text for a wrong tag changes slightly. Two recursive members with no `Literal` tag can still double when the data is invalid deep down. A tag behind a `type` alias is not seen early, only later as today.

### Test

16 levels of `Mul` build to a `Mul` in under half a second. Counting constructor calls would be steadier than a clock.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- the doubling is real and the fix removes it; the trade-off misses one input that works today

## adapters.structure-07: Plain scalars go through the whole type dispatch

- Severity: low
- Type: performance
- Where: `endpoint/src/endpoint/adapters/structure.py:75-106`. `build_value`, lines 75-106
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.structure-08
- Status: open
- Question: none
- Note: none

### Problem

Most values in a response are `str`, `int`, `float` or `bool`, and need no work. Each still goes through `open_alias`, two `get_origin` calls, `is_dataclass` and `is_typeddict` before `kind in SCALARS`. This runs for every field of every object with the default adapter.

### Evidence

10,000 dataclasses of ten fields (six plain scalars, `str | None`, `int | None`, `list[str]`, one bool). Best of five, two alternating runs, Python 3.14:

```
json.loads           about 12 ms
build, snapshot      350 ms, 379 ms
build, with the fix  271 ms, 235 ms
```
```python
import json, time
@dataclass
class R:
    a: int; b: str; c: str; d: float; e: bool
    f: str | None; g: int | None; h: list[str]; i: str; j: str
row = dict(a=1, b="x", c="y", d=1.5, e=True, f=None, g=3, h=["a", "b"], i="q", j="z")
rows = json.loads(json.dumps([row] * 10000))
best = []
for _ in range(5):
    start = time.perf_counter(); build(rows, list[R]); best.append(time.perf_counter() - start)
print(round(min(best) * 1000, 1))
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:74-107`:

```python
    """
    target = open_alias(target)
    origin = get_origin(target)

    if target is None or target is Any or isinstance(target, TypeVar):
        return value
    if origin in (Annotated, Required, NotRequired):
        return build_value(value, get_args(target)[0], at)
    if origin in (Union, UnionType):
        return build_union(value, get_args(target), at)
    if origin is Literal:
        if value in get_args(target):
            return value
        raise Mismatch(f"{at}: {value!r} is not one of {get_args(target)}")
    if target is NoneType:
        if value is None:
            return None
        raise Mismatch(f"{at}: expected null, got {type(value).__name__}")

    kind = origin or target
    if not isinstance(kind, type):
        return value
    if is_dataclass(kind):
        return build_dataclass(value, target, kind, at)
    if is_typeddict(kind):
        members = member_types(target, kind)
        known   = expect_mapping(value, at)
        return {
            key: build_value(item, members.get(key, Any), f"{at}.{key}")
            for key, item in known.items()
        }
    if kind in SCALARS or kind is object:
        return value
    if issubclass(kind, Mapping):
```

### Context

- **Callers:** `build_value` is used at `endpoint/src/endpoint/adapters/stdlib.py:46`, `endpoint/src/endpoint/adapters/structure.py:81`, `endpoint/src/endpoint/adapters/structure.py:168`, `endpoint/src/endpoint/adapters/structure.py:178`. Found by searching for the name.

### Fix

First lines of `build_value`:

```python
if target in SCALARS:
    return value
```

Keep the later check: an alias of `str` still needs it.

**Trade-offs and behavior changes:**

Two lines that look repeated, so say why in a comment. The gain is about 8 to 14 ms per 1,000 objects, which matters only for large responses.

### Test

None needed; behavior does not change.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- measured again, three runs each: 342-365 ms before, 229-242 ms after; behavior does not change

## adapters.structure-08: Several promised behaviors have no test

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/structure.py:173`, `endpoint/src/endpoint/adapters/structure.py:203-207`, `endpoint/src/endpoint/adapters/structure.py:277`, `endpoint/src/endpoint/adapters/structure.py:245`, `endpoint/src/endpoint/adapters/structure.py:144`. `build_union` line 173, `rank_members` lines 203-207, `build_scalar` line 277, `build_items` line 245, `build_dataclass` line 144
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Five changes that break documented or visible behavior leave the whole suite passing. The first matters most: JSON writes `3.0` as `3` in many APIs, so `float | str` must accept a whole number.

### Evidence

Each change was made alone in a copy and the whole suite was run. The unchanged copy passes. Each changed copy gave `1603 passed, 1 skipped`:

| Change | What breaks |
|---|---|
| `accepted = member` | `float \| str` refuses `3` |
| `rank_members` returns the records first, then the rest | `dict[str, Any] \| Card` builds a `Card`, against its docstring |
| `issubclass(kind, date)` without `time` | a `time` field cannot be read |
| `build_value(item, member, at)` in the list loop | an error no longer names the index |
| `listed = missing[0]` | only the first missing field is named |

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 102 | A `TypedDict` member is built with `at`, without its key | all of `tests` | survived | Real gap: the error no longer names the key. adapters.structure-08 (added by the verifier) |
| 7 | 144 | `", ".join(missing)` becomes `missing[0]` | all of `tests` | survived | adapters.structure-08 |
| 10 | 173 | `accepted = member`, so `float` no longer takes an `int` | all of `tests` | survived | adapters.structure-08 |
| 11 | 182 | Drop the joined reasons, so the error always says "no structure matched" | all of `tests` | survived | Real gap: the error no longer says why each member failed. adapters.structure-08 (added by the verifier) |
| 12 | 203-207 | Return the records first, then the other members | all of `tests` | survived | adapters.structure-08 |
| 14 | 245 | A list item is built with `at`, without its index | all of `tests` | survived | adapters.structure-08 |
| 17 | 277 | `issubclass(kind, date)`, without `time` | all of `tests` | survived | adapters.structure-08 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/structure.py:143-145`:

```python
    if missing:
        listed = ", ".join(missing)
        raise Mismatch(f"{at}: {kind.__name__} is missing {listed}")
```

`endpoint/src/endpoint/adapters/structure.py:172-174`:

```python
        if member in SCALARS:
            accepted = (int, float) if member is float else member
            if isinstance(value, accepted):
```

`endpoint/src/endpoint/adapters/structure.py:202-208`:

```python
    records.sort(key=lambda record: record[0], reverse=True)
    ranked = iter(records)
    return [
        member if keys is None else next(ranked)[1]
        for member, keys in zip(members, known)
    ]

```

`endpoint/src/endpoint/adapters/structure.py:244-246`:

```python
    built  = [
        build_value(item, member, f"{at}[{index}]")
        for index, item in enumerate(value)
```

`endpoint/src/endpoint/adapters/structure.py:276-278`:

```python
    try:
        if issubclass(kind, (date, time)) and isinstance(value, str):
            return kind.fromisoformat(value)
```

### Context

- **Callers:** `build_union` is used at `endpoint/src/endpoint/adapters/structure.py:83`; `rank_members` is used at `endpoint/src/endpoint/adapters/structure.py:171`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Add surviving mutations 3 and 11 of the table below. Both were rerun and pass the full suite. The tests below pass on the snapshot, and each fails on its mutant:
```python
class Holder(TypedDict): n: Card
# Mutation 3: the error names a TypedDict's key.
with pytest.raises(ResponseValidationError, match=re.escape("$.n: expected an object")):
    build({"n": 1}, Holder)
# Mutation 11: the error says why each member failed.
with pytest.raises(ResponseValidationError, match="Card is missing id"):
    build({}, Card | Two)
```

**First proposal:**

Add the tests below. No source change.

**Trade-offs and behavior changes:**

None.

### Test

Each of these fails on its changed copy and passes on the snapshot:

```python
assert build(3, float | str) == 3
assert build({"id": 1}, dict[str, Any] | Card) == {"id": 1}
assert build("10:30", time) == time(10, 30)        # datetime.time
with pytest.raises(ResponseValidationError, match=re.escape("$[1]: expected an object")):
    build([{"id": 1}, 2], list[Card])
with pytest.raises(ResponseValidationError, match="missing a, b"):
    build({}, Two)                                  # Two has required a and b
```

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- all five mutants pass the full suite and each proposed test catches its own; two more gaps belong here

## adapters.structure-09: The `Required` and `NotRequired` branch is never used

- Severity: low
- Type: simplicity
- Where: `endpoint/src/endpoint/adapters/structure.py:80`. `build_value`, line 80, and two imports
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.structure-08
- Status: open
- Question: none
- Note: none

### Problem

These markers are legal only on `TypedDict` fields. Field types come from `declared_types`, which calls `get_type_hints` without `include_extras`, and that removes them. A reader is told the walk meets them when it does not.

### Evidence

Python documentation, `typing.get_type_hints`: it replaces `Annotated[T, ...]`, `Required[T]`, `NotRequired[T]` and `ReadOnly[T]` with `T` unless `include_extras` is true. With both names removed, the full suite passes and this still builds both dates:

```python
from typing import TypedDict, Required, NotRequired
class Row(TypedDict): a: Required[date]; b: NotRequired[date]
print(build({"a": "2026-01-02", "b": "2026-01-02"}, Row))
# {'a': datetime.date(2026, 1, 2), 'b': datetime.date(2026, 1, 2)}
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 80 | Drop `Required` and `NotRequired` from the branch | all of `tests` | survived | adapters.structure-09: the two names are never reached |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:79-81`:

```python
        return value
    if origin in (Annotated, Required, NotRequired):
        return build_value(value, get_args(target)[0], at)
```

### Context

- **Callers:** `build_value` is used at `endpoint/src/endpoint/adapters/stdlib.py:46`, `endpoint/src/endpoint/adapters/structure.py:81`, `endpoint/src/endpoint/adapters/structure.py:168`, `endpoint/src/endpoint/adapters/structure.py:178`. Found by searching for the name.

### Fix

Drop the two names and their imports. With -02 the line becomes `if origin in (Annotated, Final):`.

**Trade-offs and behavior changes:**

None found. `Annotated` must stay, for a response type and for a type alias.

### Test

Existing tests cover it.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- the Python documentation says what is claimed, the full suite passes without the two names, and `TypedDict` fields still build on 3.12 and 3.14

## Considered

- **Scalars are not checked**, including inside a container. So `list[str] | list[Card]` takes the first list and returns dictionaries, and `list[Cat] | list[Dog]` builds `Cat` objects. This follows from the accepted limit and "first member that fits"; the guide promises ranking only for dataclasses and `TypedDict` types that are members themselves. Ranking by list contents would add much code for a rare type.
- **A missing `TypedDict` key is not refused.** The table in `adapters/__init__.py` says "rejected in a dataclass".
- **`Literal[Size.SMALL]` refuses `"s"`.** It looks like a bug, but it fails with a clear error, and Pydantic refuses it too.
- **`Literal[1]` accepts `True`.** Python equality, and harmless.
- **A required `InitVar` is always refused**, since `fields()` leaves it out. The error names the argument, so nothing is silently wrong.
- **`with suppress(AttributeError)`** around `__orig_class__`: needed for `slots=True`, and documented.
- **`PARSED` is shared with `dumping.py`.** One list keeps reading and writing in step.
- **`build_scalar` raises `DefinitionError`, not `Mismatch`, for another library's model.** A union must not hide that mistake by trying its next member.
- **`rank_members` keeps other members in their places.** The extra code is what keeps `dict[str, Any] | Card` in declaration order.

Every mutation tried is in `../original/modules/adapters.structure.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* **Large decimals lose digits.** `StdlibAdapter().decode(b"12345678901234567.89", Decimal)` gives `Decimal('12345678901234568')`. This is shown, but the cause is `json.loads` in `adapters/parsing.py`, which makes a float before this module sees it. `MsgspecAdapter` keeps the digits and `PydanticAdapter` loses them too. The review of `adapters.parsing` or `adapters.stdlib` should decide between a fix and a line in the guide.
* **An enum whose `_missing_` raises something other than `ValueError`** would probably escape `build_scalar` raw, as in -05. Not run. A script with such an enum would settle it.
  - Verifier: settled. An enum whose `_missing_` looks its value up in a dictionary lets a raw `KeyError` out of `build_scalar`, on 3.12 and 3.14. Rare. If it is wanted, `build_scalar` can catch the `REFUSALS` of adapters.structure-05.
* Verifier, on the large decimals above: now adapters.structure-E2 (now adapters.parsing-01), severity low.
