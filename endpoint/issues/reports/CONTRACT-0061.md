---
id: CONTRACT-0061
title: "A component mounted as it is does not use its own default model"
type: contract
severity: low
status: fixed
where: "src/endpoint/operations/base.py:194"
symbol: "BaseOperation.fill_response"
files:
  - "src/endpoint/operations/base.py"
  - "src/endpoint/adapters/generics.py"
  - "src/endpoint/adapters/__init__.py"
  - "src/endpoint/binding/__init__.py"
  - "docs/guides/components.md"
  - "tests/test_adapters.py"
depends:
  - "BUG-0131"
after: []
known_as:
  - "HUNT-002/adapters.generics-02"
question: ""
answer: ""
note: "Read binding.generics-01 before fixing: whichever lands second needs `if own:` before the second `fill_parameters`"
commits:
  - "67d626f1f0687f84c077274a94b7a1151256683a"
duplicate_of: ""
---

## Problem

A shared component may name a default model, `class Records[D = Card]`. Mounted as `-> Records`, its operations raise. The same component works through an empty subclass.

- **Actual:** `DefinitionError`: "'Records.one' returns D, which Records does not fill".
- **Expected:** `Card`. `type_arguments` says that a parameter nothing fills is absent "unless it declares a default", and a type checker reads a bare `Records` as `Records[Card]`.
- **Who meets it:** an SDK that gives a shared base a default model, on Python 3.13 or later or through `typing_extensions`. It fails on the first call, and naming the model where it is mounted avoids it, so low.

## Evidence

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

## Cause

- `fill_response` calls `type_arguments(component, self.owner)` (`base.py:194`). When the component declares the operation itself, that returns `{}` at `generics.py:55`.
- When it is inherited, as with `class Mid[D = Card](Records[D])` mounted bare, it gives `D`, the component's own parameter, and nothing then applies the default of `D`.
- `open_parameters` finds `D` still open, and `fill_response` raises.

## Context

- **Known as:** the blocked adapters.generics-03 of hunt 001 (5b35c06 and c259ffd, reverted in 6eff4b2).
- **Why those failed:** both applied the default inside `type_argument` too. That reads an instance, and an instance may have lost the type it was given. A slotted or frozen dataclass, a msgspec struct, and any dataclass decoded by Pydantic or msgspec then answered with the default instead of raising.
- **Why this one holds:** a mounted component cannot lose its argument. `Mount.resolve_child` makes a subclass for `Records[User]` (`endpoint/src/endpoint/mounts/declared.py:151`), and a class keeps its bases. So a component with an open parameter of its own was really given nothing.
- **Callers:** `plan_for` (`base.py:273`), for the blocking and async forms alike.
- **Same fault elsewhere:** `type_argument(value, generic)` raises for a bare instance of a class with a default. Leave it: its docstring says it raises if "the value did not keep it", and it cannot tell the two apart.
- **Must keep working:** `type_arguments(X, X)` must stay `{}`, because `declared_types` and `type_argument` rely on it. A parameter without a default still raises.

Legacy HUNT-002/adapters.generics-02 · local/endpoint/hunts/002/findings.md:80 · local/endpoint/hunts/002/modules/adapters.generics.md:196

`endpoint/src/endpoint/operations/base.py:194`, `BaseOperation.fill_response`; `endpoint/src/endpoint/adapters/generics.py:55`, `type_arguments`

Baseline 6d97b68b0d02. Recorded outcome fixed. Follows HUNT-001/adapters.generics-03. Legacy commits 67d626f.

## Fix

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

## Test

In `endpoint/tests/test_adapters.py`. A component with a default model, declared directly and inherited through a generic subclass, is mounted bare and returns `Dot`, blocking and async. Mounted as `Records[Other]` it returns `Other`. One with a default that names nothing raises "does not fill". Also hold what broke before: `type_argument` raises for a slotted dataclass, a frozen one and a struct made as `X[int]()`, and for a dataclass `X[int]` decoded by `PydanticAdapter` and `MsgspecAdapter`. The reverted c259ffd has tests to start from.

## Verified

- Ran the script on 3.12, 3.14 and the oldest Pydantic and msgspec: the output is as shown, and with the fix both calls give `Card(id=1)`.
- Wrote a separate set of cases, meant to get a wrong model without an error, and ran them before and after on all three. Mounted bare: the component, a generic subclass with its own default, one that wraps the parameter in a list, one mounted inside another generic component, a default that names an earlier parameter, and the async form. All give what the type checker says. Mounted with an argument, each gives that argument, and `Any` stays `Any`. A parameter with no default, and a default that names nothing, still raise.
- `type_argument` on a plain, slotted, frozen, and slotted and frozen dataclass, a struct, a frozen struct, a Pydantic model and a plain class, made bare, as `X[User]()`, through a subclass, and decoded as `X[User]` by all three adapters: the same before and after. None gives the default where `User` was meant. So the fault that blocked the first two attempts does not come back.
- One way to a wrong model remains: building a component by hand, `Records[User](runtime, prefix)`. It raised, and now uses the default, because `fill_response` sees only the class. `BaseComponent` says that an SDK never creates one directly. Added under **Trade-offs**.
- Checked with the other adapter findings, as listed under adapters.generics-01.
