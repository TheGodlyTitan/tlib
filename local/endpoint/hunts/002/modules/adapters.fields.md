# Module: adapters.fields

- Stage: verified
- File: endpoint/src/endpoint/adapters/fields.py

## adapters.fields-01: A `type` alias that names itself makes a call hang for ever

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/fields.py:114`, `open_alias`
- Files: `endpoint/src/endpoint/adapters/fields.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

`type Card = Card`, meant to give an imported `Card` a local name, makes an alias of itself. The first call of an operation that returns it never comes back, and uses a whole processor core. In async code the event loop stops too.

- **Actual:** an endless loop with no message.
- **Expected:** `DefinitionError`. `open_alias` promises one for an alias it cannot open, and `Mount.resolve_child` already refuses such an alias.
- **Who meets it:** someone who writes this by mistake and runs it before a type checker, since mypy and pyright both refuse it. That is rare, so low, but nothing shows where it hangs.

### Evidence

```python
import threading
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport, Route

type Card = Card        # meant: an imported Card

class Cards(Resource):
    PATH = "/r"

    @operation("GET", "/1")
    def one(self) -> Card: ...

class Api(Client):
    HOST = "https://api.test"

    @mount()
    def cards(self) -> Cards: ...

def call():
    try:
        print(Api(transport=MockTransport(
            [Route.json("GET", "/r/1", {"id": 1})])).cards.one())
    except Exception as exc:
        print(type(exc).__name__, "|", exc)

worker = threading.Thread(target=call, daemon=True)
worker.start()
worker.join(5)
print("still running after 5 s:", worker.is_alive())
```

```text
still running after 5 s: True
```

The same on Python 3.12.10 and 3.14.3.

### Cause

- `open_alias` loops with `while True` (line 114), and sets `target = value` (line 132). For `type A = A` the value is `A` again.
- The operation reaches it through `plan_for` (`endpoint/src/endpoint/operations/base.py:274`), `check_response` and `plain_model` (`endpoint/src/endpoint/engine/responses.py:53`), before anything is sent.

### Context

- **Known as:** U-73. Hunt 001 set `type A = A` aside because type checkers reject it. A hang with no message is still worth a few lines.
- **Callers:** `build_value` and `open_members` (`endpoint/src/endpoint/adapters/structure.py:85` and `:216`), `model_libraries` (`endpoint/src/endpoint/adapters/libraries.py:82`), `plain_model`, and `endpoint/src/endpoint/binding/resolve.py:212` for a parameter.
- **Same fault elsewhere:** two aliases that name each other, `list[A]`, and `A` as a parameter type hang in the same loop, and the fix covers them. `type U = U | None` already ends in `ResponseValidationError`. `MsgspecAdapter().convert(1, A)` called directly hangs inside msgspec, which this cannot fix; an operation is refused before it gets there.
- **Must keep working:** a recursive alias such as `type L = list[L]`. Also `Id[Id[int]]` for `type Id[T] = T`, which opens the same alias twice and is right.

### Fix

Give the loop a limit.

```python
ALIAS_LIMIT = 100
"""How many aliases in a row are opened before they must be going round."""

    opened = target
    for _ in range(ALIAS_LIMIT):
        ...                             # The loop's body, unchanged.
    raise DefinitionError(
        f"type alias {getattr(opened, '__name__', opened)} only leads to "
        f"other aliases, so it names no type",
    )
```

- **Tried:** yes, in a scratch copy with the other findings of these two reports. The script prints `DefinitionError | type alias Card only leads to other aliases, so it names no type` at once. The recursive and nested aliases above still work. The full suite gives the baseline counts on 3.12 and 3.14.
- **Behavior changes:** an error instead of a hang.
- **Trade-offs:** a chain of 100 or more real aliases would be refused.
- **Rejected:** remembering the aliases seen. By name it refuses `Id[Id[int]]`, and by whole target it misses `type G[T] = G[list[T]]`, which is different each time.

### Test

In `endpoint/tests/test_adapters.py`: `open_alias` raises `DefinitionError` for `type A = A`, for two aliases naming each other, and for `type G[T] = G[list[T]]`. `open_alias(Id[Id[int]])` is `int`. If the fix is lost, the test hangs, so run it in a daemon thread and fail when `join(5)` leaves it alive.

### Verified

- Ran the script on 3.12, 3.14 and the oldest Pydantic and msgspec: it hangs as shown, and with the fix it prints the `DefinitionError` at once.
- With the fix, `type G[T] = G[list[T]]` and two aliases naming each other raise. `Id[Id[int]]` is `int`, and `type L = list[L]` and `type J = dict[str, J] | int` still build, as before.
- Checked with the other adapter findings, as listed under adapters.generics-01, which changes two lines inside the same loop. The two merge without a conflict.

## adapters.fields-02: A field typed as an ordinary `Protocol` raises a bare `TypeError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:389`, `build_scalar`
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.structure-01
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A model field is typed with a `Protocol` that lacks `@runtime_checkable`. Decoding into it with `StdlibAdapter` raises an error from inside `typing`, which `except EndpointError` misses and which does not name the class.

- **Actual:** `TypeError: Instance and class checks can only be used with @runtime_checkable protocols`.
- **Expected:** `DefinitionError`, as `PydanticAdapter` and `MsgspecAdapter` give for the same model. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`".
- **Who meets it:** someone who types a response field with a protocol. No JSON value can satisfy one, so it fails the first time and never works. Hence low.

### Evidence

```python
from dataclasses import dataclass
from typing import Protocol
from endpoint import StdlibAdapter

class HasName(Protocol):
    name: str

@dataclass
class Holder:
    held: HasName

try:
    print(StdlibAdapter().decode(b'{"held": {"name": "x"}}', Holder))
except Exception as exc:
    print(type(exc).__name__, "|", exc)
```

```text
TypeError | Instance and class checks can only be used with @runtime_checkable protocols
```

The same on Python 3.12.10 and 3.14.3.

### Cause

A protocol is a class, but none of the kinds `build_value` knows, so it reaches `build_scalar`. That calls `isinstance(value, kind)` (line 389), and Python refuses it for such a protocol. `StdlibAdapter.convert` catches only `Mismatch` and `RecursionError`.

### Context

- **Known as:** U-17. The change belongs in `structure.py`; it is filed here because the lead was.
- **Callers:** only `build_value`. A union member reaches it the same way: `HasName | Card` raises for a valid card too.
- **Same fault elsewhere:** `AdapterRegistry` sends such a model to `StdlibAdapter`.
- **Must keep working:** a `@runtime_checkable` protocol takes a value that satisfies it (`test_a_protocol_with_a_data_member_takes_what_satisfies_it`).
- **Order:** adapters.structure-01 changes the `except` a few lines above in the same function, and says that a `DefinitionError` from there must pass through a union. This one is such an error, so keep it outside that `try`.

### Fix

```python
    try:
        if isinstance(value, kind):
            return value
    except TypeError as exc:
        raise DefinitionError(
            f"StdlibAdapter cannot tell what satisfies {kind.__name__}: {exc}",
        ) from exc
```

Add it to the `DefinitionError` entry of the docstring.

- **Tried:** yes, in the scratch copy with the other findings of these two reports. The verifier added adapters.structure-01. The script gives `DefinitionError | StdlibAdapter cannot tell what satisfies HasName: ...`. The full suite gives the baseline counts on 3.12 and 3.14.
- **Behavior changes:** another error class, with the original as its cause.
- **Trade-offs:** in a union with a model listed after the protocol, a valid object still fails, now with an Endpoint error that names the protocol.
- **Rejected:** checking `_is_runtime_protocol`, a private name in `typing`.

### Test

In `endpoint/tests/test_adapters.py`, beside `test_a_protocol_with_a_data_member_takes_what_satisfies_it`: a protocol without the decorator, alone and as `HasName | None`, raises `DefinitionError` naming the protocol.

### Verified

- Ran the script on 3.12, 3.14 and the oldest Pydantic and msgspec: the output is as shown, and with the fix it is the `DefinitionError`.
- Ran it together with adapters.structure-01, which the author had not: the new error stays outside that `try` and passes through a union. `HasName | None` and `HasName | Card` raise it. `Card | HasName` still gives the card, and `None` is still accepted.
- Checked with the other adapter findings, as listed under adapters.generics-01.

## Checked

- Every problem looked at here became a finding or proved wrong.
