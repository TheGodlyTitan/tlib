# Module: adapters.pydantic

- Stage: verified
- File: endpoint/src/endpoint/adapters/pydantic.py

## adapters.pydantic-01: With `PydanticAdapter`, a null or odd value in an enum, validator or dataclass can let a raw Python error out

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:109`, `PydanticAdapter.convert`; `endpoint/src/endpoint/adapters/pydantic.py:82`, `PydanticAdapter.decode`
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_properties.py`
- Depends: adapters.structure-01
- After: none
- Question: When code in a model (a validator, `_missing_`, `__post_init__`) fails with an `AttributeError`, `KeyError`, `TypeError` or `ArithmeticError`, should `PydanticAdapter` (a) raise `ResponseValidationError` with the original as its cause, or (b) let it out as Pydantic does, and say so in the errors guide? Recommended: (a), because the guide promises that every exception is an `EndpointError` and `StdlibAdapter` already does this. Its cost: a plain mistake in a validator also reads as a bad response until you look at the cause, and code that catches the raw error stops matching. (b) keeps mistakes obvious, but one unexpected null gets past `except EndpointError`.
- Note: none
- Verdict: confirmed

### Problem

A model may clean a value before it is checked, with `value.strip()` in a validator or `value.lower()` in an enum's `_missing_`. If the server sends `null` there, the call raises a bare `AttributeError`, which `except EndpointError` misses.

- **Actual:** `AttributeError`, `KeyError`, `TypeError` or `InvalidOperation` escapes `decode` and `convert`.
- **Expected:** `ResponseValidationError`. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`".
- **Who meets it:** anyone using `PydanticAdapter` with the case-insensitive `_missing_` shown in Python's own `enum` documentation, or a "before" validator that expects text, when that field is null. Medium because an ordinary model fails visibly, as in adapters.structure-01.

### Evidence

```python
from enum import Enum
from pydantic import BaseModel, field_validator
from endpoint import PydanticAdapter

class Color(Enum):                  # as in Python's own enum documentation
    RED = "red"

    @classmethod
    def _missing_(cls, value):
        value = value.lower()
        for member in cls:
            if member.value == value:
                return member
        return None

class Pen(BaseModel):
    color: Color

class Named(BaseModel):
    name: str

    @field_validator("name", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip()

def attempt(body, target):
    try:
        print(repr(PydanticAdapter().decode(body, target)))
    except Exception as exc:
        print(type(exc).__name__, "|", exc)

attempt(b'{"color": "RED"}', Pen)
attempt(b'{"color": null}', Pen)
attempt(b'{"name": null}', Named)
```

```text
Pen(color=<Color.RED: 'red'>)
AttributeError | 'NoneType' object has no attribute 'lower'
AttributeError | 'NoneType' object has no attribute 'strip'
```

The same on Python 3.12.10 and 3.14.3, with Pydantic 2.14.4.

### Cause

- Pydantic turns only `ValueError` and `AssertionError` from a user's code into its `ValidationError`, and lets the rest through.
- `decode` (lines 80 and 82) and `convert` (lines 107 and 109) catch only Pydantic's own errors.
- `decode_body` (`endpoint/src/endpoint/engine/responses.py:147` and `:155`) adds no handling of its own.

### Context

- **Known as:** U-34 (the Pydantic half: a stdlib dataclass whose `__post_init__` raises), the Pydantic part of U-92 (`convert(Decimal("sNaN"), Rank)` raises `InvalidOperation`), and the note on enums under Unproven in adapters.structure. One cause, one fix.
- **All forms checked:** a `__post_init__`, a validator and `_missing_`, each through `decode` and `convert`.
- **Same fault elsewhere:** `MsgspecAdapter` is adapters.msgspec-01. `StdlibAdapter` is adapters.structure-01.
- **Must keep working:** a type Pydantic cannot build stays `DefinitionError`. `PydanticUndefinedAnnotation` is a `NameError` and `PydanticUserError` a `RuntimeError`, so neither is in `REFUSALS`. `ValidationError` is a `ValueError`, so in `decode` its own clause, which tells bad JSON from a bad value, must come first.
- **Useful:** `REFUSALS` (`endpoint/src/endpoint/adapters/structure.py:64`) is the tuple to reuse. adapters.structure-01 widens its docstring, so that one goes first.
- **Earlier decision:** hunt 001 listed this under Considered, as Pydantic's documented behavior. adapters.structure-05 later chose the other way for `StdlibAdapter`; hence the question.

### Fix

Catch `REFUSALS` where a value is validated. Build the validator in a `try` of its own, so that an error from building a type is not blamed on the response.

```python
from .structure import REFUSALS

    # the same in decode, with validate_json
        try:
            adapter = self.adapter_for(target)
        except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
            raise unbuildable(target, exc) from exc

        try:
            return adapter.validate_python(value)
        except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
            raise unbuildable(target, exc) from exc     # A type built late.
        except REFUSALS as exc:                         # ValidationError too.
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
```

In `decode`, keep the `ValidationError` clause and add the `REFUSALS` one after it. In `convert`, drop the import of `ValidationError`, which is then unused.

- **Tried:** yes, together with adapters.msgspec-01 and -02 in one scratch copy. The script gives `ResponseValidationError` twice. The full suite on 3.12 and 3.14 fails only the four cases of `test_a_value_that_still_escapes` that no longer escape. mypy and pyright are clean, and ruff reported only the unused import.
- **Behavior changes:** these errors become `ResponseValidationError`, with the original as `__cause__`. Code that catches, say, `KeyError` from its own validator would miss it.
- **Trade-offs:** in a union such as `Color | Card`, a valid card still fails, now with an Endpoint error: Pydantic stops at the first error, and an adapter cannot make it go on. A mistake inside a validator is reported as a validation error.
- **Rejected:** `except Exception`, which would hide faults that have nothing to do with the value.

### Test

In `endpoint/tests/test_adapters.py`, in the Pydantic section: a "before" validator calling `value.strip()`, an enum whose `_missing_` calls `value.lower()`, and a stdlib dataclass whose `__post_init__` calls `Decimal(...)`. A null or `"n/a"`, through both `decode` and `convert`, raises `ResponseValidationError` with the original as `__cause__`.

In `endpoint/tests/test_properties.py`, delete the `PydanticAdapter` case of `test_a_value_that_still_escapes` (line 302). It is a strict expected failure, so the suite fails until it goes. Move it into a test that expects `ResponseValidationError`.

### Verified

- Ran the script on 3.12 and 3.14 with Pydantic 2.14.4, and on 3.12 with 2.4.2: the output is as shown, and with the fix both raw errors become `ResponseValidationError`.
- A genuine mistake, a validator calling a method that does not exist, becomes a `ResponseValidationError` too. The `AttributeError` is its `__cause__`, with the traceback down to the line in the validator, so nothing is lost, but the error blames the response. `NameError`, `NotImplementedError`, `OSError` and `RecursionError` still come out as they are.
- Bad JSON and a body that is not UTF-8 stay `ResponseDecodingError`, and a type that cannot be built stays `DefinitionError`.
- Checked with the other adapter findings, as listed under adapters.generics-01. It merges with adapters.registry-01, which changes `dump_model` in the same file, without a conflict.
- Ran U-24 on both versions of Pydantic: `null` on 2.14.4 and an error on 2.4.2, as the docstring says, so Considered is right. The entry under Unproven happens as written.
- Changed: the question now gives both choices and their cost. Medium stands, for the same reason as adapters.structure-01: it is the enum from Python's own documentation, met by one null.

## adapters.pydantic-02: With `PydanticAdapter`, a type that cannot be built can let a raw Python error out

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/pydantic.py:79`, `PydanticAdapter.decode`
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: adapters.pydantic-01
- Question: none
- Note: Put the errors only in the clause around `adapter_for`. In the one that validates, they would blame the model for a bad value.
- Verdict: confirmed

### Problem

A dataclass names something its module does not have, holds a typing mistake, or has a Pydantic hook that fails.

- **Actual:** `AttributeError`, `SyntaxError` or whatever the hook raised.
- **Expected:** `DefinitionError`, which the adapter raises for every other type it cannot build.
- **Who meets it:** someone writing a new model, on its first use.

### Evidence

```python
import json
from dataclasses import dataclass
from endpoint import PydanticAdapter, StdlibAdapter

@dataclass
class Missing:
    title: "json.Missing"  # a name the module does not have

@dataclass
class Broken:
    title: "str["          # a typing mistake

class Money:               # a type whose own hook fails
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler): return {}["amount"]

for adapter in (StdlibAdapter(), PydanticAdapter()):
    for kind in (Missing, Broken, Money):
        try: adapter.convert({"title": "Dune"}, kind); print("built")
        except Exception as exc:
            print(type(adapter).__name__, kind.__name__, "->", type(exc).__name__)
```

```text
StdlibAdapter Missing -> DefinitionError
StdlibAdapter Broken -> DefinitionError
StdlibAdapter Money -> ResponseValidationError
PydanticAdapter Missing -> AttributeError
PydanticAdapter Broken -> SyntaxError
PydanticAdapter Money -> KeyError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`adapter_for` builds a `TypeAdapter` inside the `try` that validates. That `try` names only Pydantic's own errors, and Pydantic passes these three through.

### Context

- **Callers:** `engine/responses.py`, for every body
- **Same fault elsewhere:** adapters.msgspec-03 is the same fault there. `StdlibAdapter` is right for the first two.
- **Must keep working:** a wrong value is still `ResponseValidationError`
- **Useful:** adapters.pydantic-01 already moves the building into a `try` of its own, which is where this belongs

### Fix

Add the errors to the clause adapters.pydantic-01 puts round `adapter_for`, in `decode` and `convert`.

```python
        try:
            adapter = self.adapter_for(target)
        except (
            PydanticUserError, PydanticUndefinedAnnotation,
            NameError, SyntaxError, *REFUSALS,
        ) as exc:
            raise unbuildable(target, exc) from exc
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_adapters.py`, the Pydantic section: the three types of the script raise `DefinitionError` from `decode` and `convert`, with the original as `__cause__`.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: removed the claim that Pydantic 2.4.2 already gives `DefinitionError` for the first type. It gives `AttributeError`, like the newest.

## adapters.pydantic-03: Sending a Pydantic model whose own code fails, or that could not be built, raises a raw error

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:142`, `PydanticAdapter.encode`
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: adapters.pydantic-02
- Question: none
- Note: Wider than first reported: a computed field on an ordinary, valid model fails the same way. Catch `NameError` and `SyntaxError` too.
- Verdict: confirmed

### Problem

A request body is a Pydantic model with a computed field, and its code fails for the values given. Or the model could not be built, and the body was made with `model_construct`, which skips validation. Sending either raises an error that `except EndpointError` misses.

- **Actual:** `AttributeError`, `KeyError` or whatever the code raised, and `PydanticUserError` for a name that is not defined.
- **Expected:** `RequestEncodingError`, as for every other body the adapter cannot write, a failing field or model serializer included. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`".
- **Who meets it:** someone sending a model whose computed field does not allow for a value left out, or writing a new model and filling it with `model_construct`. The value is the caller's own, no example does this, and it fails visibly, so low.

### Evidence

```python
from pydantic import BaseModel, ConfigDict, computed_field
from endpoint import PydanticAdapter

class Person(BaseModel):
    name: str | None = None

    @computed_field
    @property
    def label(self) -> str: return self.name.upper()

class Money:                    # a type whose own hook fails
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler): return {}["amount"]

class Order(BaseModel):
    model_config = ConfigDict(defer_build=True)
    total: Money

class Note(BaseModel):
    text: "Txet"                # a typing mistake

for body in (Person(), Order.model_construct(total=1), Note.model_construct(text="x")):
    try: print(PydanticAdapter().encode(body))
    except Exception as exc: print(type(body).__name__, "->", type(exc).__name__)
```

```text
Person -> AttributeError
Order -> KeyError
Note -> PydanticUserError
```

Python 3.14 and 3.12 with Pydantic 2.14.4. With 2.4.2 on 3.12, `Person` and `Order` are the same and `Note` gives `RequestEncodingError`. The code before this hunt's fixes gives the same.

### Cause

`json.dumps` calls `dump_model`, whose `model_dump` runs the computed fields, or makes Pydantic try the build again. Pydantic wraps an error from a serializer in one that is a `ValueError`, but passes one from a computed field or a type hook through. Line 142 catches only `(TypeError, ValueError, RecursionError)`, and `PydanticUserError` is a `RuntimeError`.

### Context

- **Callers:** `AdapterRegistry.encode` passes the error on, and `encode_body` and `to_builtins` in `endpoint/src/endpoint/engine/bodies.py`, which also serve forms and multipart bodies
- **Same fault elsewhere:** `decode` and `convert` are adapters.pydantic-01 and adapters.pydantic-02. A Pydantic dataclass that could not be built fails the same way here, and the same clause covers it
- **Must keep working:** a NaN is still `RequestEncodingError`, and an error from a field or model serializer already is
- **Useful:** `REFUSALS`, already imported there, holds `TypeError` and `ValueError`

### Fix

```python
        from pydantic import PydanticUserError

        try:
            ...
        except (
            PydanticUserError, NameError, SyntaxError, RecursionError, *REFUSALS,
        ) as exc:
```

- **Tried:** yes, in a scratch copy: the script gives `RequestEncodingError` for all three on 3.14, 3.12, and 3.12 with Pydantic 2.4.2. The tests in `endpoint/tests` pass on 3.14 and with the oldest dependencies. ruff and mypy are clean
- **Behavior changes:** the class of these errors only, with the original as `__cause__`
- **Trade-offs:** a plain mistake in a computed field reads as a body that cannot be written until you look at the cause, as one in a serializer does today. Another `RuntimeError` or an `OSError` from such code still comes out as it is, as in `decode`
- **Rejected:** `except Exception`, which would hide faults that have nothing to do with the value

### Test

In `endpoint/tests/test_adapters.py`, the Pydantic section: the three bodies of the script raise `RequestEncodingError`, the first two with the original as `__cause__`.

### Verified

- Ran the script on 3.14 and 3.12 with Pydantic 2.14.4, and on 3.12 with 2.4.2, at bfc7e98 and d1083c5: the first report's two cases are as it said.
- Changed: added the computed field, found by raising seven kinds of error from hooks, serializers, computed fields and an overridden `model_dump`. It needs neither `model_construct` nor a broken type, so the title, type and problem now name it.
- Changed: the first fix let out a `NameError` or `SyntaxError` from the same code, which `decode` reports for a type it cannot build. Both are now caught.
- Compared old and new code on 16 other bodies, among them NaN, null, dates, sets, dataclasses and a lone surrogate: no difference, so nothing that works today changes and no question is needed.
- Ran the tests in `endpoint/tests` with the fix, which the author had not. This was together with a small correction to adapters.pydantic-02.
- Low stands: it fails visibly, on the caller's own value, and no example or API that meets it is known.

## Checked

- **U-24**: true, documented and tested, and no change is worth proposing. `PydanticAdapter().encode(model)` sends `{"v": null}` for a NaN in an `Any` field on Pydantic 2.14.4, and refuses it on 2.4.2. The docstring of `encode` (line 120) says so, and `test_pydantic_never_writes_the_word_nan_for_an_any_field` holds it. By then Pydantic has already written `None`, which looks like the null that a user's own serializer chose, and `test_pydantic_sends_a_null_a_json_serializer_chose` needs that one sent. A `float` field holding NaN is refused.
- **U-92** (Pydantic part): real, in adapters.pydantic-01.
