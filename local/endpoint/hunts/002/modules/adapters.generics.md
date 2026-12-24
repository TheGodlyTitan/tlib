# Module: adapters.generics

- Stage: verified
- File: endpoint/src/endpoint/adapters/generics.py

## adapters.generics-01: A type parameter's default can leave a field as plain dictionaries, or refuse a class that never uses it

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/generics.py:68`, `type_arguments`; `endpoint/src/endpoint/adapters/fields.py:53`, `member_types`; `endpoint/src/endpoint/adapters/fields.py:166`, `argument_for`
- Files: `endpoint/src/endpoint/adapters/generics.py`, `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: Should defaults be (a) applied everywhere, which costs 3 to 12 microseconds a row for a generic dataclass that relies on one, and makes a text default that names nothing raise a `DefinitionError` where a field needs it, or (b) left as they are, with a line in the models guide saying to write every argument? Recommended: (a), because the type checker promises a model and the dictionary comes with no error; (b) costs nothing and is fair if you expect nobody to use defaults.
- Note: none
- Verdict: confirmed

### Problem

A generic model may give a type parameter a default. Two kinds of default are not applied, so the field holds the plain dictionary the server sent. A third case raises an error for a parameter no field uses.

- **Actual:** `class Wrote[A, B = A]` used as `Wrote[Card]` leaves `B` a dictionary. `Page[T = "Card"]` leaves its items dictionaries. Subclassing a class whose text default cannot be read from the subclass raises `DefinitionError`, even if nothing uses that parameter.
- **Expected:** `Card` objects, and no error for the unused one. mypy and pyright both reveal `Card` for the first and `list[Card]` for the second. `argument_for` promises "its argument, default or `Any`".
- **Who meets it:** an SDK with such a default, on Python 3.13 or later or through `typing_extensions`. No example or guide here has one, so low, although two of the cases are silent.

### Evidence

```python
from dataclasses import dataclass
from typing import Generic
from typing_extensions import TypeVar
from endpoint import DefinitionError, StdlibAdapter

# Python 3.13 writes these as class Wrote[A, B = A] and so on.
A     = TypeVar("A")
Same  = TypeVar("Same", default=A)
Text  = TypeVar("Text", default="Card")
Named = TypeVar("Named", default="Nowhere")

@dataclass
class Card:
    id: int

@dataclass
class Wrote(Generic[A, Same]):
    sent: A
    kept: Same

@dataclass
class Page(Generic[Text]):
    items: list[Text]

@dataclass
class Unused(Generic[A, Named]):
    item: A

@dataclass
class UnusedCard(Unused[Card]): ...

def attempt(value, target):
    try:
        print(StdlibAdapter().convert(value, target))
    except DefinitionError as exc:
        print("DefinitionError |", exc)

attempt({"sent": {"id": 1}, "kept": {"id": 2}}, Wrote[Card])   # U-16
attempt({"items": [{"id": 1}]}, Page)                          # U-03
attempt({"item": {"id": 1}}, Unused[Card])
attempt({"item": {"id": 1}}, UnusedCard)                       # U-25
```

```text
Wrote(sent=Card(id=1), kept={'id': 2})
Page(items=[{'id': 1}])
Unused(item=Card(id=1))
DefinitionError | UnusedCard names a type that cannot be resolved at runtime: name 'Nowhere' is not defined
```

The same on Python 3.12.10 and 3.14.3. The native syntax was run on 3.14: `class LT[A, B = "list[A]"]` with `class LTS(LT[Card])` raises `name 'A' is not defined`.

### Cause

Defaults are applied in two places, and each misses something.

- Python writes a default into the arguments as it stands: `Wrote[Card].__args__` is `(Card, A)`, and `LT[Card].__args__` is `(Card, 'list[A]')`.
- `member_types` (`fields.py:53`) and `open_alias` (`fields.py:130`) pair those with `bind_arguments`, so `B` is filled with the bare parameter `A` or with text. `build_value` returns a value as it came for either. `argument_for` (`fields.py:159`) would fill a default, but is not asked, since `B` counts as filled.
- `type_arguments` (`generics.py:81`) does fill a default that names an earlier parameter, but only for a base class, and never resolves one written as text.
- `written_arguments` (`generics.py:68`, and `fields.py:89` for a `TypedDict`) resolves every argument in the subclass's scope, where `A` does not exist, before anyone knows that it is only a default. That is the third case.

### Context

- **Known as:** U-03, U-25, and the `B = A` half of U-16. U-25 came with adapters.generics-01 of hunt 001 (c4b8457).
- **Callers:** `member_types` is called by `build_value` and `build_dataclass` (`endpoint/src/endpoint/adapters/structure.py:109` and `:141`). `type_arguments` is called by `declared_types` (`fields.py:99`), `type_argument` (`endpoint/src/endpoint/binding/generics.py:84`) and `fill_response` (`endpoint/src/endpoint/operations/base.py:194`).
- **Same fault elsewhere:** dataclasses, `TypedDict` types, generic aliases, and an operation inherited from a base with a text default, all checked. In that last case Pydantic and msgspec raise `DefinitionError` and `StdlibAdapter` returns a dictionary. A `Wrote[Card]` decoded by Pydantic or msgspec also keeps the dictionary, but there the library reads the class itself, so this fix does not reach it.
- **Must keep working:** a default that cannot be read must raise only where it is needed (`test_an_unreadable_default_is_not_read_for_a_written_argument` and the test after it). A `*Ts` default stays open. A parameter that nothing fills must stay absent from `type_arguments`, so that an operation can report it.
- **Useful:** a parameter written as `[A]` has `__module__ == "typing"`, so a text default must be read in the scope of the class or alias that declares it, not of the parameter.

### Fix

Bind arguments and defaults in one function, used by `type_arguments`, `member_types`, `open_alias` and the `TypedDict` branch of `declared_types`. It drops what is only a default, resolves the rest where it was written, then reads each default where it was declared.

```python
# generics.py
def bind_defaults(kind, parameters, args, owner=None):
    """Pair the parameters of `kind` with arguments, or else their defaults."""
    given = bind_arguments(parameters, args)
    # ``Pair[int]`` writes the default of ``B = list[A]`` as it is.
    unfilled = [each for each in parameters if takes_default(each, given)]
    for parameter in unfilled:
        given.pop(parameter, None)
    if owner is not None:
        # What fills a ``*Ts`` is a tuple of them.
        given = {
            name: written_arguments(owner, each) if isinstance(each, tuple)
            else written_arguments(owner, (each,))[0]
            for name, each in given.items()
        }
    for parameter in unfilled:
        # Left out where it cannot be read, so only what needs it fails.
        with suppress(DefinitionError):
            given[parameter] = fill_parameters(
                read_default(parameter, kind), given,
            )
    return given

def takes_default(parameter, given):
    if isinstance(parameter, TypeVarTuple) or not has_default(parameter):
        return False
    if parameter not in given:
        return True
    try:
        return bool(given[parameter] == parameter.__default__)
    except UNRESOLVED:
        return False

@lru_cache(maxsize=1024)
def read_default(parameter, kind):
    try:
        [default] = resolve_names((parameter.__default__,), kind)
    except UNRESOLVED as exc:
        raise DefinitionError(...) from exc     # The text argument_for has.
    return default

# type_arguments, in place of lines 68 to 82
        given = bind_defaults(origin, own_parameters(origin), args, owner)

# fields.py: member_types, then open_alias
    filled = bind_defaults(kind, parameters, get_args(target))
            args   = get_args(target)
            filled = bind_defaults(alias, alias.__type_params__, args)

# fields.py: declared_types, the TypedDict branch
                filled = bind_defaults(
                    origin, origin.__parameters__, get_args(base), kind,
                )
                hints.update({
                    name: fill_type(hint, filled)
                    for name, hint in declared_types(origin).items()
                })

# fields.py: argument_for, in place of its own try
    return fill_type(read_default(parameter, parameter), filled)
```

`resolve_names(args, kind)` is the body of `written_arguments` without its `try`, so both share it.

- **Tried:** yes, in a scratch copy, together with the other four findings of these two reports. The script gives four built results. The full suite gives the baseline counts, 3023 passed on 3.12 and 3031 on 3.14. ruff, mypy and pyright are clean.
- **Behavior changes:** these fields hold models instead of dictionaries. A text default that names nothing raises `DefinitionError` where a field needs it. A default of `None` now means null, as it already did in a subclass, so `Page[int]` with `[T, M = None]` refuses an object for `M`.
- **Trade-offs:** decoding a list of 10,000 rows, best of several runs, in microseconds a row on 3.14 (3.12 is alike):

| Row | Before | After |
|---|---|---|
| One field, default applies | 6.4 | 9.5 |
| One field, no default | 6.4 | 7.4 |
| Eight fields, default applies | 32 | 41 |
| Eight fields, no default | 33 to 40 | 35 to 38, within the noise |
| Not generic | 4 to 5 | the same |
| One field, an unused default that cannot be read | 12 | 26 to 36 |

  The last row is slow because `lru_cache` does not keep an error, so the name is looked up for each row. Nobody realistically ships such a default, so it is not worth more code. `P[User, A]` written inside a class that has the same old-style `TypeVar` `A` still cannot be told from `P[User]`; that is so today.
- **Rejected:** resolving text only in `argument_for`: it is not called when the default is already among the arguments, and it does not know the declaring class.

### Test

In `endpoint/tests/test_adapters.py`, after `test_a_default_naming_an_earlier_parameter_is_filled`, with `typing_extensions.TypeVar` so that it runs on 3.12. Each of `Wrote[Dot]`, a bare `Page` with a text default, its subclass, a `TypedDict` and a generic alias builds a `Dot`. `UnusedCard` builds. A needed default that names nothing raises `DefinitionError`. A base given `["Dot", int]` for its `*Ts` still builds both. Using the `unreadable` fixture's approach, `class LT[A, B = "list[A]"]` with a subclass of `LT[Dot]` builds a list of `Dot` on 3.13 and later.

### Verified

- Ran the script on 3.12 and 3.14, and on 3.12 with Pydantic 2.4.2 and msgspec 0.18.4: the output is as shown, and with the fix all four are built. mypy and pyright reveal `Card`, `list[Card]` and `Card` for the native forms.
- In one scratch copy with all ten adapter findings of this run (structure-01, fields-01 and -02, generics-01 to -03, registry-01, pydantic-01, msgspec-01 and -02), and the four expected failures in `test_properties.py` that they fix deleted, the suite gives 3023 passed on 3.12 and 3031 on 3.14. ruff, mypy, pyright (both Pythons) and the docstring check are clean. pyright was rerun because the author ran it before the last line was added.
- Tried to make it pick a wrong model: a text argument `P[int, "Card"]` that spells the same as the library's own default but names another class, written in a base of a dataclass and of a `TypedDict`. It still gives the writer's class, because Python keeps an argument as a `ForwardRef` and a default as text.
- Measured again, several runs of each (see **Trade-offs**), and added the slow case the author had missed. The cache keeps at most 1,024 classes: of 4,000 made and dropped, 1,024 stayed alive with the fix and without it, as `declared_types` already has the same limit.
- Looked for a cheaper place. `member_types` runs once a row, and its result cannot be cached by target, because `A | B` equals `B | A` and the two build differently.
- Changed: the costs, and the question, which now offers leaving it. Low stands: no example or guide meets it.

## adapters.generics-02: A component mounted as it is does not use its own default model

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/operations/base.py:194`, `BaseOperation.fill_response`; `endpoint/src/endpoint/adapters/generics.py:55`, `type_arguments`
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/src/endpoint/adapters/generics.py`, `endpoint/src/endpoint/adapters/__init__.py`, `endpoint/src/endpoint/binding/__init__.py`, `endpoint/docs/guides/components.md`, `endpoint/tests/test_adapters.py`
- Depends: adapters.generics-01
- After: none
- Question: none
- Note: Replaces the blocked adapters.generics-03 of hunt 001
- Verdict: confirmed

### Problem

A shared component may name a default model, `class Records[D = Card]`. Mounted as `-> Records`, its operations raise. The same component works through an empty subclass.

- **Actual:** `DefinitionError`: "'Records.one' returns D, which Records does not fill".
- **Expected:** `Card`. `type_arguments` says that a parameter nothing fills is absent "unless it declares a default", and a type checker reads a bare `Records` as `Records[Card]`.
- **Who meets it:** an SDK that gives a shared base a default model, on Python 3.13 or later or through `typing_extensions`. It fails on the first call, and naming the model where it is mounted avoids it, so low.

### Evidence

```python
from dataclasses import dataclass
from typing import Generic
from typing_extensions import TypeVar
from endpoint import Client, DefinitionError, Resource, mount, operation
from endpoint.testing import MockTransport, Route

@dataclass
class Card:
    id: int

# Python 3.13 writes this as class Records[D = Card](Resource[D]).
D = TypeVar("D", default=Card)

class Records(Resource[D], Generic[D]):
    PATH = "/r"

    @operation("GET", "/1")
    def one(self) -> D: ...

class Cards(Records): ...

class Api(Client):
    HOST = "https://api.test"

    @mount()
    def bare(self) -> Records: ...

    @mount()
    def cards(self) -> Cards: ...

api = Api(transport=MockTransport([Route.json("GET", "/r/1", {"id": 1})]))
print(api.cards.one())
try:
    print(api.bare.one())
except DefinitionError as exc:
    print("DefinitionError |", exc)
```

```text
Card(id=1)
DefinitionError | 'Records.one' returns D, which Records does not fill; name a model for it where the class is subclassed, or Any for untyped data
```

The same on Python 3.12.10 and 3.14.3.

### Cause

- `fill_response` calls `type_arguments(component, self.owner)` (`base.py:194`). When the component declares the operation itself, that returns `{}` at `generics.py:55`.
- When it is inherited, as with `class Mid[D = Card](Records[D])` mounted bare, it gives `D`, the component's own parameter, and nothing then applies the default of `D`.
- `open_parameters` finds `D` still open, and `fill_response` raises.

### Context

- **Known as:** the blocked adapters.generics-03 of hunt 001 (5b35c06 and c259ffd, reverted in 6eff4b2).
- **Why those failed:** both applied the default inside `type_argument` too. That reads an instance, and an instance may have lost the type it was given. A slotted or frozen dataclass, a msgspec struct, and any dataclass decoded by Pydantic or msgspec then answered with the default instead of raising.
- **Why this one holds:** a mounted component cannot lose its argument. `Mount.resolve_child` makes a subclass for `Records[User]` (`endpoint/src/endpoint/mounts/declared.py:151`), and a class keeps its bases. So a component with an open parameter of its own was really given nothing.
- **Callers:** `plan_for` (`base.py:273`), for the blocking and async forms alike.
- **Same fault elsewhere:** `type_argument(value, generic)` raises for a bare instance of a class with a default. Leave it: its docstring says it raises if "the value did not keep it", and it cannot tell the two apart.
- **Must keep working:** `type_arguments(X, X)` must stay `{}`, because `declared_types` and `type_argument` rely on it. A parameter without a default still raises.

### Fix

Apply the component's own defaults in `fill_response`, after what its bases fill. `bind_defaults` comes from adapters.generics-01.

```python
        model = fill_parameters(model, type_arguments(component, self.owner))
        # One mounted as it is has nothing but its own defaults.
        own   = bind_defaults(component, own_parameters(component), ())
        model = fill_parameters(model, own)
```

Pass `bind_defaults` on through `adapters/__init__.py` and `binding/__init__.py`, as `fill_parameters` is. In the docstring of `type_arguments`, say that a class's own parameters are never filled. In the components guide, "One a subclass leaves out raises `DefinitionError`" gains "unless it has a default".

- **Tried:** yes, with adapters.generics-01. `Records`, `Mid` and an async component mounted bare return `Card`; `Records[User]` and `Mid[User]` return `User`; a component whose parameter has no default still raises.
- **The cases that broke the earlier attempts** were run on 3.12 and 3.14, before and after, with identical results. They are `type_argument` on a plain, slotted, frozen, and slotted and frozen dataclass, a struct, a Pydantic model and a plain class, each made bare and as `X[User]()`, and the four dataclasses decoded as `X[User]` by all three adapters. Each gives `User` or raises, and none gives the default.
- The full suite gives the baseline counts on both Pythons.
- **Behavior changes:** only calls that raised now work. A default of `None` means `-> None`, so the body is dropped.
- **Trade-offs:** `type_argument` still ignores a default. A component built by hand as `Records[User](runtime, prefix)`, which the docstring of `BaseComponent` rules out, now answers with the default where it raised.
- **If adapters.generics-01 is not done:** this needs only a few lines of its own, reading `__default__` of each of `own_parameters(component)` in turn.
- **Rejected:** returning defaults from `type_arguments(owner, owner)`, as both earlier attempts did: it reaches instances.

### Test

In `endpoint/tests/test_adapters.py`. A component with a default model, declared directly and inherited through a generic subclass, is mounted bare and returns `Dot`, blocking and async. Mounted as `Records[Other]` it returns `Other`. One with a default that names nothing raises "does not fill". Also hold what broke before: `type_argument` raises for a slotted dataclass, a frozen one and a struct made as `X[int]()`, and for a dataclass `X[int]` decoded by `PydanticAdapter` and `MsgspecAdapter`. The reverted c259ffd has tests to start from.

### Verified

- Ran the script on 3.12, 3.14 and the oldest Pydantic and msgspec: the output is as shown, and with the fix both calls give `Card(id=1)`.
- Wrote a separate set of cases, meant to get a wrong model without an error, and ran them before and after on all three. Mounted bare: the component, a generic subclass with its own default, one that wraps the parameter in a list, one mounted inside another generic component, a default that names an earlier parameter, and the async form. All give what the type checker says. Mounted with an argument, each gives that argument, and `Any` stays `Any`. A parameter with no default, and a default that names nothing, still raise.
- `type_argument` on a plain, slotted, frozen, and slotted and frozen dataclass, a struct, a frozen struct, a Pydantic model and a plain class, made bare, as `X[User]()`, through a subclass, and decoded as `X[User]` by all three adapters: the same before and after. None gives the default where `User` was meant. So the fault that blocked the first two attempts does not come back.
- One way to a wrong model remains: building a component by hand, `Records[User](runtime, prefix)`. It raised, and now uses the default, because `fill_response` sees only the class. `BaseComponent` says that an SDK never creates one directly. Added under **Trade-offs**.
- Checked with the other adapter findings, as listed under adapters.generics-01.

## adapters.generics-03: A subclass of a generic model with a `Final` or open-ended tuple field raises a bare `TypeError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/generics.py:168`, `fill_parameters`
- Files: `endpoint/src/endpoint/adapters/generics.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: none
- Note: Not the blocked adapters.generics-03 of hunt 001, which is adapters.generics-02 here
- Verdict: confirmed

### Problem

A generic dataclass has a field `Final[T]` or `tuple[date, *tuple[T, ...]]`. Decoding into `Box[Card]` works. Decoding into `class CardBox(Box[Card])` raises an error from inside `typing`.

- **Actual:** `TypeError: typing.Final accepts only single type`.
- **Expected:** the same result as `Box[Card]`. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`".
- **Who meets it:** an SDK with such a field in a shared generic model, or an operation returning such a tuple from a shared base. No example here has one, and it fails on the first call, so low.

### Evidence

```python
from dataclasses import dataclass
from datetime import date
from typing import Final
from endpoint import StdlibAdapter
from endpoint.adapters import fill_parameters

@dataclass
class Card:
    id: int

@dataclass
class Fixed[T]:
    item: Final[T]

@dataclass
class FixedCard(Fixed[Card]): ...

@dataclass
class Row[T]:
    cells: tuple[date, *tuple[T, ...]]

@dataclass
class CardRow(Row[Card]): ...

def attempt(value, target):
    try:
        print(StdlibAdapter().convert(value, target))
    except Exception as exc:
        print(type(exc).__name__, "|", exc)

one, row = {"item": {"id": 1}}, {"cells": ["2026-01-02", {"id": 1}]}
attempt(one, Fixed[Card])
attempt(one, FixedCard)
attempt(row, Row[Card])
attempt(row, CardRow)
[T] = Row.__type_params__
print(fill_parameters(tuple[date, *tuple[T, ...]], {T: int}))
```

```text
Fixed(item=Card(id=1))
TypeError | typing.Final accepts only single type. Got (<class '__main__.Card'>,).
Row(cells=(datetime.date(2026, 1, 2), Card(id=1)))
TypeError | typing.Unpack accepts only single type. Got (tuple[__main__.Card, ...],).
tuple[datetime.date, tuple[int, ...]]
```

The same on Python 3.12.10 and 3.14.3.

### Cause

`fill_parameters` rebuilds an annotation as `origin[args]` (line 168), with `args` always a tuple.

- `Final` and `Unpack` take one type, and refuse a tuple holding one.
- For a starred `*tuple[T, ...]`, `get_origin` is plain `tuple`, so the star is lost in the last line of the output. It then means one item that is itself a tuple. `get_type_hints` turns the star into `Unpack` for a field or a return type, so those raise instead.

### Context

- **The ID:** hunt 001 has another adapters.generics-03, about parameter defaults, which was reverted in 6eff4b2. That one is adapters.generics-02 here. Name the hunt, endpoint-002, in the commit message.
- **Known as:** U-18, which named only the lost star. The `TypeError` and `Final` are the same line, and are how a user meets it.
- **Callers:** `declared_types` (`endpoint/src/endpoint/adapters/fields.py:99`), `type_arguments`, `fill_response` (`endpoint/src/endpoint/operations/base.py:194`) and `type_argument` (`endpoint/src/endpoint/binding/generics.py:85`).
- **Same fault elsewhere:** `fill_type` in `fields.py` lets `typing` do the substitution, and is right. `Required` and `NotRequired` in a generic `TypedDict` go that way and work.
- **Must keep working:** `UnionType` is rebuilt through `Union`, and `Annotated` keeps its notes.
- **Useful:** `spread_members` (`endpoint/src/endpoint/adapters/structure.py:334`) reads both the star and `Unpack`.

### Fix

Pass a single argument by itself, and put the star back as `Unpack`.

```python
    # ``*tuple[T, ...]`` has `tuple` as its origin, and `Unpack` takes one
    # type and no tuple of them.
    if getattr(annotation, "__unpacked__", False):
        return Unpack[origin[args]]
    made = args[0] if len(args) == 1 else args
    return (Union if origin is UnionType else origin)[made]
```

- **Tried:** yes, in the same scratch copy. The script builds all four, and the last line is `tuple[datetime.date, typing.Unpack[tuple[int, ...]]]`. An operation returning such a tuple works too. The full suite gives the baseline counts on 3.12 and 3.14.
- **Behavior changes:** only what raised, or lost its star.
- **Trade-offs:** none
- **Rejected:** catching the `TypeError` as a `DefinitionError`: the declaration is valid, and pyright and mypy both read it.

### Test

In `endpoint/tests/test_adapters.py`, beside `test_a_final_field_is_built_into_its_type`: subclasses of `Fixed[Dot]` and `Row[Dot]` build the same values as `Fixed[Dot]` and `Row[Dot]`. `fill_parameters(tuple[date, *tuple[T, ...]], {T: int})` equals `tuple[date, Unpack[tuple[int, ...]]]`.

### Verified

- Ran the script on 3.12, 3.14 and the oldest Pydantic and msgspec: the output is as shown, and with the fix all four are built.
- Ran `fill_parameters` before and after on 16 forms: `Callable`, `ParamSpec` classes, `*Ts` filled with none and one, unions with `None`, `type[T]`, `Annotated`, and a starred tuple inside a list. Only the forms that raised or lost their star changed; `ClassVar[T]` and `Required[T]` passed in directly are fixed too.
- Checked with the other adapter findings, as listed under adapters.generics-01. Added the warning about the ID under **Context**.
- Ran U-05, the `*Ts` half of U-16 and the entry under Unproven on both Pythons: they happen as written and belong where they are. With the fixes, `type_argument(Two[int](), Link)` still raises.

## Checked

- **U-05**: it happens, and is right. In `class Both(L, R)`, `L` is written without its argument, which means `Any`. For the field, pyright reveals `Unknown` and mypy `Any`, and strict mypy asks for the missing argument. An unfilled parameter is `Any` throughout `StdlibAdapter`, so the dictionary is what was declared. With `L[User]`, both fields are built. Rechecked on 3.12 and 3.14.
