# Module: adapters.structure

- Stage: verified
- File: endpoint/src/endpoint/adapters/structure.py

## adapters.structure-01: An enum or list class that refuses a value lets a raw error out, and can break a valid response

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:386`, `build_scalar`; `endpoint/src/endpoint/adapters/structure.py:331`, `build_items`
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

An enum can define `_missing_` to accept other spellings, usually with `value.lower()`. If the server sends `null`, a number or an object there, the default adapter raises a bare `AttributeError`. In a union such as `Color | Card`, a valid card fails too, because the next member is never tried.

- **Actual:** `AttributeError`, `KeyError` or `TypeError` escapes. A list, set or deque subclass whose constructor raises one does the same, except that `TypeError` is already caught there.
- **Expected:** `ResponseValidationError`, and in a union the next member is tried. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`", and `build_dataclass` already does this for `__post_init__`.
- **Who meets it:** anyone using the case-insensitive `_missing_` shown in Python's own `enum` documentation with the default `StdlibAdapter`, when a field is null or a union holds an object. Collection subclasses that raise such errors are rare. Medium because an ordinary enum fails visibly.

### Evidence

```python
from enum import Enum
from dataclasses import dataclass
from endpoint import StdlibAdapter

class Color(Enum):                  # as in Python's own enum documentation
    RED = "red"

    @classmethod
    def _missing_(cls, value):
        value = value.lower()
        for member in cls:
            if member.value == value:
                return member
        return None

@dataclass
class Card:
    id: int

class Ranked(list[str]):
    def __init__(self, items=()):
        super().__init__(items)
        self.ranks = [{"gold": 1}[item] for item in self]

def attempt(body, target):
    try:
        print(repr(StdlibAdapter().decode(body, target)))
    except Exception as exc:
        print(type(exc).__name__, "|", exc)

attempt(b'"RED"', Color)
attempt(b'null', Color)
attempt(b'[3]', list[Color])
attempt(b'{"id": 1}', Color | Card)  # a valid body
attempt(b'["tin"]', Ranked)
```

```text
<Color.RED: 'red'>
AttributeError | 'NoneType' object has no attribute 'lower'
AttributeError | 'int' object has no attribute 'lower'
AttributeError | 'dict' object has no attribute 'lower'
KeyError | 'tin'
```

The same on Python 3.12.10 and 3.14.3.

### Cause

- `build_value` (`endpoint/src/endpoint/adapters/structure.py:123`) sends an enum to `build_scalar`, which calls `kind(value)` at line 383. Python runs `_missing_` there and passes its error on.
- Line 386 catches only `(ValueError, ArithmeticError)`.
- `build_items` calls `kind(built)` at line 330, and line 331 catches only `(TypeError, ValueError)`.
- `build_union` (line 203) and `StdlibAdapter.convert` (`endpoint/src/endpoint/adapters/stdlib.py:47`) handle only `Mismatch`, so anything else passes through both.

### Context

- **Known as:** U-09 (with U-35) for the enum, U-29 for the collection. One cause, one fix.
- **Callers:** only `build_value`, lines 122-123. Mapping keys and list items reach it through `build_value`, so they are affected and fixed too: `dict[Look, int]` let a `KeyError` out.
- **Same fault elsewhere:** `PydanticAdapter.convert` lets the same enum errors out raw; that is `adapters/pydantic.py`, listed under Unproven. `MsgspecAdapter` raises `ResponseValidationError` for the errors tried.
- **Must keep working:** `RecursionError` must not be caught here, since `StdlibAdapter.convert` reports it as nesting too deeply. The two `DefinitionError`s, at lines 300 and 393, must still pass through a union.
- **Useful:** `REFUSALS` (line 64) is the tuple `build_dataclass` catches, added in hunt 001 by adapters.structure-05 (a1f24ef). Its test, `test_any_ordinary_error_from_post_init_is_a_validation_error`, is the model for the new one.

### Fix

Catch `REFUSALS` in both places, as `build_dataclass` does. Change the docstring of `REFUSALS`, which speaks only of a model.

```python
REFUSALS = (ValueError, TypeError, ArithmeticError, AttributeError, LookupError)
"""What a model, enum or collection raises when it cannot take a value."""

    # build_items
    try:
        return kind(built)
    except REFUSALS as exc:
        raise Mismatch(f"{at}: {exc}") from exc

    # build_scalar
    except REFUSALS as exc:
        raise Mismatch(f"{at}: {exc}") from exc
```

- **Tried:** yes, both `except` lines in a scratch copy. The script then gives `ResponseValidationError` three times for the raw errors and `Card(id=1)` for the union. The full suite gives the baseline counts: 3023 passed on 3.12 and 3031 on 3.14. ruff, mypy and pyright are clean.
- **Behavior changes:** these errors become `ResponseValidationError`, and a union goes on to its next member. The original stays in the chain of causes.
- **Trade-offs:** a programming mistake inside `_missing_`, such as returning something that is not a member, is also reported as a validation error. `__post_init__` already behaves so. The message for a `KeyError` is only the key, such as `$: 'tin'`.
- **Rejected:** `except Exception`, which would take the `RecursionError` that `convert` reports.

### Test

In `endpoint/tests/test_adapters.py`, beside the `__post_init__` test: an enum whose `_missing_` calls `value.lower()`, and one that looks the value up in a dictionary. `None` and an unknown key raise `ResponseValidationError`, with the original as `told.value.__cause__.__cause__`. `{"id": 1}` as `Color | Dot` gives `Dot(1)`. A list subclass whose constructor raises `KeyError` raises `ResponseValidationError`.

### Verified

- Ran the script on 3.12 and 3.14: the output is as shown. With the fix it gives three `ResponseValidationError` and `Card(id=1)`.
- Ran the full suite on 3.12 and 3.14 with the fix beside the engine ones: no failure from it. Ran ruff and pyright, which the author had not.
- Only errors that escaped raw before change, so no input that works today is refused. Medium stands: the enum is the one in Python's own documentation, and it fails visibly.
- Ran the cases under Considered and Minor on both versions: they hold and belong there.

## adapters.structure-02: `StdlibAdapter` accepts items for a type that says the list is empty

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:307`, `build_items`
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: Refuse items for a type declared as `tuple[()]`? Today `StdlibAdapter` returns them, and the other two adapters refuse. Refusing makes a call that works today fail; leaving it keeps the three adapters different. Recommended: leave it, since no API declares a list that is always empty
- Note: none
- Verdict: confirmed

### Problem

A model declares `tuple[()]`, and the response holds `[1]`.

- **Actual:** `(1,)`.
- **Expected:** `ResponseValidationError`, as the other two adapters give.
- **Who meets it:** nobody: no API declares a list that is always empty.

### Evidence

```python
from endpoint import MsgspecAdapter, PydanticAdapter, StdlibAdapter

for adapter in (StdlibAdapter(), PydanticAdapter(), MsgspecAdapter()):
    try: result = adapter.convert([1], tuple[()])
    except Exception as exc: result = type(exc).__name__
    print(type(adapter).__name__, "->", result)
```

```text
StdlibAdapter -> (1,)
PydanticAdapter -> ResponseValidationError
MsgspecAdapter -> ResponseValidationError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`get_args` is empty for `tuple[()]` and for a bare `tuple`, and `build_items` is given only those arguments.

### Context

- **Callers:** `build_value` at `adapters/structure.py:122`
- **Same fault elsewhere:** `tuple[*Ts]` in a class named as `Cells[()]`, which was not run
- **Must keep working:** a bare `tuple` takes any number of items
- **Useful:** none

### Fix

Pass the target to `build_items` instead of its arguments, and treat `tuple[()]` as a tuple of no members.

```python
    members  = get_args(target)
    is_empty = kind is tuple and get_origin(target) is tuple and not members
    if is_empty or kind is tuple and members and members[-1] is not Ellipsis:
        ...  # as today, which refuses a wrong count
```

- **Tried:** yes: the script gives `ResponseValidationError` three times, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** such a value is refused
- **Trade-offs:** a call that works today fails
- **Rejected:** none

### Test

In `endpoint/tests/test_adapters.py`: `[1]` is refused, `[]` gives `()`, and a bare `tuple` still takes `[1]`.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Nobody had tried the fix. Tried it: the three adapters agree, `[]` still gives `()`, and a bare `tuple` and `tuple[int, ...]` are unchanged. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the question, whose reason was wrong (`build_items` has one caller), and the fix, whose sketch did not check that the class is `tuple`.

## adapters.structure-03: `StdlibAdapter` returns a plain `dict` for `Counter`, `OrderedDict` and `defaultdict`, and leaves a `Counter`'s keys as text

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/structure.py:361`, `build_mapping`
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: Build `Counter`, `OrderedDict` and `defaultdict` as declared? Today each comes back as a plain `dict`, and a `Counter`'s keys stay text. Building them changes the class of a result that works today, and a `defaultdict` then adds a key that is only read; refusing them would make such a model fail; leaving it keeps the wrong keys. Recommended: leave it, since no model here declares one
- Note: none
- Verdict: confirmed

### Problem

A model declares `Counter[date]` or another kind of dictionary.

- **Actual:** a plain `dict`; for `Counter[date]` the keys are not dates.
- **Expected:** the declared class, as Pydantic gives, or a refusal.
- **Who meets it:** nobody here declares one. `dict[date, int]` works.

### Evidence

```python
from collections import Counter, OrderedDict, defaultdict
from datetime import date
from endpoint import PydanticAdapter, StdlibAdapter

for kind in (dict[date, int], Counter[date], OrderedDict[date, int], defaultdict[date, int]):
    for adapter in (StdlibAdapter(), PydanticAdapter()):
        print(type(adapter).__name__, repr(adapter.convert({"2026-01-02": 3}, kind)))
```

```text
StdlibAdapter {datetime.date(2026, 1, 2): 3}
PydanticAdapter {datetime.date(2026, 1, 2): 3}
StdlibAdapter {'2026-01-02': 3}
PydanticAdapter Counter({datetime.date(2026, 1, 2): 3})
StdlibAdapter {datetime.date(2026, 1, 2): 3}
PydanticAdapter OrderedDict({datetime.date(2026, 1, 2): 3})
StdlibAdapter {datetime.date(2026, 1, 2): 3}
PydanticAdapter defaultdict(<class 'int'>, {datetime.date(2026, 1, 2): 3})
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`build_mapping` reads the types only when there are two, and `Counter` has one. It always returns a `dict`.

### Context

- **Callers:** `build_value` at `adapters/structure.py:118`
- **Same fault elsewhere:** none
- **Must keep working:** `dict`, `Mapping` and `TypedDict`
- **Useful:** none

### Fix

Pass the target and its class to `build_mapping`. A single argument is a `Counter`'s key. A bare `dict` has none, and stays as it is.

```python
    members = get_args(target)
    if len(members) == 1:  # A `Counter` names only its key.
        members = (*members, int)
    named, member = members if len(members) == 2 else (Any, Any)
    built = {...}  # as today
    if kind is defaultdict:
        factory  = get_origin(member) or member
        is_known = members and isinstance(factory, type)
        return defaultdict(factory if is_known else None, built)
    return kind(built) if kind in (Counter, OrderedDict) else built
```

- **Tried:** yes: the script gives what Pydantic gives, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of the result
- **Trade-offs:** reading a missing key of a `defaultdict` adds it, where the plain `dict` raises `KeyError`
- **Rejected:** none

### Test

In `endpoint/tests/test_adapters.py`: each class comes back as declared, with its keys built.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Nobody had tried the fix. The sketch failed for a bare `dict`, which has no arguments. Corrected it and tried it: every class of the script comes back as declared, and `dict`, `Mapping`, `MutableMapping` and `ChainMap` are unchanged. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the fix, the question, and Files, since `adapters/stdlib.py` needs no change.

## adapters.structure-04: `StdlibAdapter` refuses every valid `Flag` value, and accepts a list in its place

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:122`, `build_value`
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: adapters.structure-01
- Question: Should a flag be read before a later member of a union that also takes the number? Today `Perm | int` gives the plain `3`, because the flag always refuses; with the fix it gives `Perm.READ|WRITE`, and `Perm | bool` gives `Perm.READ` for `true`. The choices are (a) accept that, which changes those two declarations for a caller who compares a plain `Flag` with a number, or (b) leave flags unread everywhere, which keeps every valid flag field failing. Recommended: (a), because `build_union` promises the first member that fits, and `Color | int` with an `IntEnum` already does this.
- Note: The fix is a branch of its own before the `Mapping` one, not a longer exclusion on the `Collection` line, so that an enum of dictionaries is read too.
- Verdict: confirmed

### Problem

A model has a field typed as an `IntFlag` or `Flag`, such as file permissions. The default adapter refuses the number the server sends. If the server sends a list instead, it is returned as a plain list.

- **Actual:** `3` raises `ResponseValidationError: expected a list, got int`. `[3]` gives `File(perm=[3])`.
- **Expected:** `3` gives `Perm.READ|WRITE` and `[3]` is refused, as with the other two adapters. The docstring of `structure.py` says "enums and dates are read from their wire form".
- **Also:** any enum that is a collection or mapping. One with `__iter__`, `__len__` and `__contains__` of its own refuses its valid value, and `class Size(tuple, Enum)` or `class Kind(dict, Enum)` returns the plain list or dictionary, valid or not.
- **Who meets it:** anyone who types a response field with a flag and uses `StdlibAdapter`. No example does, and the valid case fails visibly, so low.

### Evidence

```python
from enum import IntFlag
from dataclasses import dataclass
from endpoint import StdlibAdapter, PydanticAdapter, MsgspecAdapter

class Perm(IntFlag):
    READ  = 1
    WRITE = 2

@dataclass
class File:
    perm: Perm

for adapter in (StdlibAdapter(), PydanticAdapter(), MsgspecAdapter()):
    for body in (b'{"perm": 3}', b'{"perm": [3]}'):
        try: print(type(adapter).__name__, "->", adapter.decode(body, File))
        except Exception as exc: print(type(adapter).__name__, "->", type(exc).__name__, "|", str(exc).splitlines()[0])
```

```text
StdlibAdapter -> ResponseValidationError | response does not satisfy <class '__main__.File'>: $.perm: expected a list, got int
StdlibAdapter -> File(perm=[3])
PydanticAdapter -> File(perm=<Perm.READ|WRITE: 3>)
PydanticAdapter -> ResponseValidationError | response does not satisfy <class '__main__.File'>: 1 validation error for File
MsgspecAdapter -> File(perm=<Perm.READ|WRITE: 3>)
MsgspecAdapter -> ResponseValidationError | response does not satisfy <class '__main__.File'>: Expected `int`, got `array` - at `$.perm`
```

The same on Python 3.14, on 3.12, and on 3.12 with the oldest dependencies. The code before this batch gives the same, so no fix here caused it.

### Cause

A flag's members have `__iter__`, `__len__` and `__contains__`, so `issubclass(kind, Collection)` is true for the class. `build_value` sends it to `build_items` before `build_scalar`, which reads enums, is reached. An enum that is also a `Mapping` goes to `build_mapping` in the same way.

### Context

- **Callers:** `StdlibAdapter.convert`, and `AdapterRegistry`, which picks `StdlibAdapter` for a dataclass
- **Same fault elsewhere:** hunt 001 fixed the same mistake for query values (messages.query-01, 3f8ee37). The other two adapters are right
- **Must keep working:** a list, set or deque subclass, a plain enum, and `class Pair(list, Enum)`, which is read correctly today
- **Sending:** needs no change. `json` writes an `IntFlag` as its number, and `plain_value` a `Flag`
- **Useful:** `Enum` is already imported in `structure.py`

### Fix

```python
    if kind in SCALARS or kind is object:
        return value
    if issubclass(kind, Enum):      # A `Flag` is a ``Collection`` too.
        return build_scalar(value, kind, at)
    if issubclass(kind, Mapping):
```

- **Tried:** yes, in a scratch copy of 09a7cc9 with the fix of adapters.msgspec-05. `StdlibAdapter` then agrees with the other two in the script. The full suite passes on 3.14 and 3.12, and `endpoint/tests` on the oldest dependencies. ruff, mypy, pyright and the docstring check are clean.
- **Behavior changes:** a flag field accepts its number, and refuses a list it returned unbuilt before. `Perm | int` gives the flag (see **Question**). An enum of tuples refuses the list it returned unbuilt, as `PydanticAdapter` does and as a plain enum with tuple values already does here
- **Trade-offs:** none
- **Rejected:** adding `Enum` to the exclusion on the `Collection` line. It fixes flags, but an enum of dictionaries still returns a plain dictionary.

### Test

In `endpoint/tests/test_adapters.py`: `3` as an `IntFlag` and as a `Flag` gives the combined member, and `[3]` raises `ResponseValidationError`. Each combined member is encoded as `3`. With the answer (a), `Perm | int` gives the flag.

### Verified

- Ran the script on 3.14, on 3.12 and on 3.12 with the oldest dependencies: the output is as shown, and as expected with the fix.
- Compared 65 pairs of type and value before and after, on the same three, and with the other two adapters on 3.14. They cover `Flag`, `IntFlag`, `StrEnum`, an `IntEnum`, iterable enums, enums of tuples, lists, sets and dictionaries, `Literal`, `Annotated`, containers and unions.
- An unknown bit gives `<Perm: 8>` for an `IntFlag` and is refused for a `Flag`, `0` gives the empty flag, and `true` and `1.0` give `Perm.READ`, all as in `PydanticAdapter`. `Literal[Perm.READ]`, a plain enum, `list[str]` and `set[int]` are unchanged. A flag read is sent back as its number.
- `dict[Perm, str]` still refuses `"1"`, as `dict[IntEnum, str]` does. That is the known limit for keys that hunt 001 recorded.
- Changed the fix to a branch of its own, added the enums of dictionaries and tuples, and added the question: the union is the one input that works today and gives a different result.
- Low stands: no example or named API has such a field, and the valid case fails visibly.

## Checked

- **adapters.structure-09** (decision, not a U- lead): keep the `Required`/`NotRequired` names in `build_value`, line 90. Rechecked: `type R = Required[date]` in a `TypedDict` still builds a date on 3.12 and 3.14, and mypy and pyright both refuse that alias. Recommended: keep. It is two names on a line that is needed anyway, it has a test, and without it the date would silently stay text.
