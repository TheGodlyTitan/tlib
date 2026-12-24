# Module: adapters.msgspec

- Stage: verified
- File: endpoint/src/endpoint/adapters/msgspec.py

## adapters.msgspec-01: With `MsgspecAdapter`, a value the model or msgspec refuses can let a raw Python error out

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/msgspec.py:74`, `MsgspecAdapter.convert`; `endpoint/src/endpoint/adapters/msgspec.py:61`, `MsgspecAdapter.decode`
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_properties.py`
- Depends: adapters.structure-01
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A model's `__post_init__` often parses a value, for example with `Decimal(...)`. If the server sends `"n/a"`, the call raises `decimal.InvalidOperation` instead of an Endpoint error. Some odd values make msgspec itself raise a raw error in the same place.

- **Actual:** `InvalidOperation`, `KeyError` or `AttributeError` from `__post_init__` escapes `decode` and `convert`. `convert` also lets out `UnicodeEncodeError` for a lone surrogate, and `ValueError` for two odd numbers (see **Context**).
- **Expected:** `ResponseValidationError`. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`", and `StdlibAdapter` already does this for the same dataclass.
- **Who meets it:** a client using `MsgspecAdapter` whose struct or dataclass parses in `__post_init__`. No example does. Low because it needs such a model and fails visibly.

### Evidence

```python
from decimal import Decimal
from endpoint import Client, MsgspecAdapter, Response
from endpoint.testing import MockTransport
import msgspec

class Price(msgspec.Struct):
    amount: str

    def __post_init__(self):
        self.amount = Decimal(self.amount)

class Book(msgspec.Struct):
    id: int

def attempt(kind, media, body):
    class Api(Client):
        HOST    = "https://library.test"
        ADAPTER = MsgspecAdapter

    def answer(request):
        return Response(200, {"content-type": media}, body, request)

    try:
        print(Api(transport=MockTransport(fallback=answer)).request("GET", "/x", kind))
    except Exception as exc:
        print(type(exc).__name__, "|", exc)

attempt(Price, "application/json", b'{"amount": "n/a"}')
attempt(list[Book], "text/csv; charset=utf-7", b"id\n+2AA-\n")
```

```text
InvalidOperation | [<class 'decimal.ConversionSyntax'>]
UnicodeEncodeError | 'utf-8' codec can't encode character '\ud800' in position 0: surrogates not allowed
```

The same on Python 3.12.10 and 3.14.3, with msgspec 0.23.0.

### Cause

- `decode_body` (`endpoint/src/endpoint/engine/responses.py:147` for JSON, line 155 after a codec) calls `decode` or `convert`, and adds no handling of its own.
- msgspec turns only `ValueError` and `TypeError` from `__post_init__` into its `ValidationError`. Anything else passes through it.
- `convert` catches `TypeError`, `NameError`, `msgspec.ValidationError` and `RecursionError` (lines 72 and 74). `decode` adds `msgspec.DecodeError` and `UnicodeDecodeError` (line 61).
- The last three rows of the table below are errors msgspec raises itself, as a plain `ValueError` or its subclass `UnicodeEncodeError`.

### Context

- **Known as:** U-34 (the msgspec half), U-90, and the msgspec parts of U-91 and U-92. One cause, one fix.

| Lead | Call | Raw error | Can a response cause it? |
|---|---|---|---|
| U-34 | `decode` and `convert`, `__post_init__` raises | `InvalidOperation`, `KeyError`, `AttributeError` | Yes |
| U-90 | `convert("\ud800", kind)`, any kind but text or `Any` | `UnicodeEncodeError` | Only CSV or a form labelled `utf-7`, `unicode_escape` or `raw_unicode_escape` |
| U-91 | `convert(10 ** 5000, Rank)`, or to a `Literal` | `ValueError` | No: codecs give text, and `decode` refuses it properly |
| U-92 | `convert(Decimal("sNaN"), float)` | `ValueError` | No, for the same reason |

- **Same fault elsewhere:** `PydanticAdapter` is adapters.pydantic-01. `StdlibAdapter` was fixed for `__post_init__` in hunt 001 (adapters.structure-05); its enums and collections are adapters.structure-01. An enum's `_missing_` is not affected here: msgspec checks enums itself.
- **Must keep working:** `TypeError` and `NameError` mean a type msgspec cannot build, and stay `DefinitionError`, so that clause must come first. A body that is not UTF-8 stays `ResponseDecodingError`: `UnicodeDecodeError` is a `ValueError`, so the new clause in `decode` must come last. `test_a_type_msgspec_cannot_build_is_a_definition_error` and `test_a_body_that_is_not_utf_8_is_a_decoding_error` hold both.
- **Useful:** `REFUSALS` (`endpoint/src/endpoint/adapters/structure.py:64`) is the tuple to reuse. adapters.structure-01 widens its docstring, so that one goes first.
- **Earlier decision:** hunt 001 listed an escaping `KeyError` here under Considered, as the model author's code. adapters.structure-05 later decided the other way for `StdlibAdapter`, and this follows it.

### Fix

Catch `REFUSALS` last in both methods.

```python
from .structure import REFUSALS

    # decode, after the ResponseDecodingError clause
        except REFUSALS as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    # convert
        except (msgspec.ValidationError, RecursionError, *REFUSALS) as exc:
```

- **Tried:** yes, together with adapters.msgspec-02 and adapters.pydantic-01 in one scratch copy. Both calls above give `ResponseValidationError`. The full suite on 3.12 and 3.14 fails only the four cases of `test_a_value_that_still_escapes` that no longer escape. mypy and pyright are clean.
- **Behavior changes:** these errors become `ResponseValidationError`, with the original as `__cause__`.
- **Trade-offs:** an annotation such as `"json.Missing"`, which msgspec cannot resolve, raises a raw `AttributeError` today and would be a `ResponseValidationError`, though the declaration is at fault. The message still names what is missing. A mistake inside `__post_init__` is reported as a validation error too, as in `StdlibAdapter`.
- **Rejected:** `except Exception`, which would hide `MemoryError` and faults in Endpoint.

### Test

In `endpoint/tests/test_adapters.py`, in the msgspec section: a struct and a dataclass whose `__post_init__` raises `ArithmeticError`, `KeyError` and `AttributeError`, through both `decode` and `convert`. Each raises `ResponseValidationError` with the original as `__cause__`.

In `endpoint/tests/test_properties.py`, delete the three `MsgspecAdapter` cases of `test_a_value_that_still_escapes` (lines 298, 303 and 304). They are strict expected failures, so the suite fails until they go. Move them into a test that expects `ResponseValidationError`. Do not add their values to `ODD`: `10 ** 5000` and `Decimal("sNaN")` still escape elsewhere (see Minor in adapters.stdlib).

### Verified

- Ran the script on 3.12 and 3.14 with msgspec 0.23.0, and on 3.12 with 0.18.4: the output is as shown, and with the fix both are `ResponseValidationError`.
- A genuine mistake in `__post_init__` becomes a `ResponseValidationError` whose `__cause__` is the `AttributeError`, with its traceback. msgspec already treats a `TypeError` or `ValueError` there as a bad value, so no question is needed: nothing that works today changes.
- Bad JSON and a body that is not UTF-8 stay `ResponseDecodingError`. `"json.Missing"` changes as **Trade-offs** says, on both versions of msgspec.
- Checked with the other adapter findings, as listed under adapters.generics-01.

## adapters.msgspec-02: On the oldest supported msgspec, sending an enum of floats raises a raw `EncodeError`

- Severity: low
- Type: compatibility
- Where: `endpoint/src/endpoint/adapters/msgspec.py:95`, `MsgspecAdapter.encode`
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

On msgspec 0.18.4, sending an enum whose values are neither text nor whole numbers raises msgspec's own error.

- **Actual:** `msgspec.EncodeError`, which is not an `EndpointError`.
- **Expected:** `RequestEncodingError`, or the body, as from msgspec 0.19.0 on. `endpoint/docs/compatibility.md:25` supports 0.18.4 and later.
- **Who meets it:** only a user held at msgspec 0.18.4 who sends such an enum. Low because it is rare and fails visibly.

### Evidence

```python
from enum import Enum
from endpoint import MsgspecAdapter

class Rate(Enum):
    HALF = 0.5

try:
    print(MsgspecAdapter().encode({"rate": Rate.HALF}))
except Exception as exc:
    print(type(exc).__module__, type(exc).__name__, "|", exc)
```

```text
msgspec EncodeError | Only enums with int or str values are supported
```

That is Python 3.12.10 with msgspec 0.18.4. Versions 0.19.0, 0.20.0, 0.21.1, 0.22.0 and 0.23.0 write `b'{"rate":0.5}'`. An enum holding `None` behaves the same way.

### Cause

- `msgspec.json.encode` (line 87) raises `EncodeError`, whose base is `msgspec.MsgspecError`, not `ValueError`.
- Line 95 catches only `(TypeError, ValueError, RecursionError)`.

### Context

- **Known as:** U-21, first half. The second half is under Minor.
- **Callers:** `AdapterRegistry.encode` (`endpoint/src/endpoint/adapters/registry.py:140`) passes the error on.
- **Same fault elsewhere:** none. Decoding into such an enum gives `DefinitionError` on every version.
- **Must keep working:** the check for NaN below line 88 raises `ValueError` and must still be caught.
- **Useful:** none

### Fix

Name msgspec's base error in the clause. `msgspec` is already imported there.

```python
        except (
            msgspec.MsgspecError, TypeError, ValueError, RecursionError,
        ) as exc:
```

- **Tried:** yes, in the scratch copy of adapters.msgspec-01. On 0.18.4 the script gives `RequestEncodingError`. Full suite results are listed there.
- **Behavior changes:** only the class of this error, on 0.18.4.
- **Trade-offs:** none
- **Rejected:** raising the oldest supported version to 0.19.0, a larger promise to change for one enum.

### Test

In `endpoint/tests/test_adapters.py`, the msgspec section: encode an enum of a float. Either the body is `b'{"rate":0.5}'` or `RequestEncodingError` is raised. It can fail only in the CI job for the oldest versions.

### Verified

- Ran the script on 3.12 with msgspec 0.18.4: the output is as shown, and with the fix it is `RequestEncodingError`. On 0.23.0 the body is written, before and after.
- The full suite on 3.12 with Pydantic 2.4.2 and msgspec 0.18.4 gives the same failures with the fix as without it, all in two examples that need newer versions (`endpoint/docs/compatibility.md:27`), and one more that comes by chance: the `SystemError` under Unproven, which a direct call also gives without the fix.
- Ran U-20 and the second half of U-21 on the old and new versions: both are true, are already Endpoint errors that name the cause, and belong under Minor.
- Checked with the other adapter findings, as listed under adapters.generics-01.

## adapters.msgspec-03: With `MsgspecAdapter`, a typing mistake in a model's annotation raises a raw `SyntaxError`

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/msgspec.py:55`, `MsgspecAdapter.decode`
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: adapters.msgspec-01
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A model has a quoted annotation with a mistake in it, such as `"str["`.

- **Actual:** a raw `SyntaxError` from the first call that reads the model.
- **Expected:** `DefinitionError`, which `StdlibAdapter` raises for the same model.
- **Who meets it:** someone writing a new model, on its first use. The message shows the mistake.

### Evidence

```python
from dataclasses import dataclass
from endpoint import MsgspecAdapter, StdlibAdapter

@dataclass
class Book:
    title: "str["  # a typing mistake

for adapter in (StdlibAdapter(), MsgspecAdapter()):
    for call in (
        lambda: adapter.decode(b'{"title": "Dune"}', Book),
        lambda: adapter.convert({"title": "Dune"}, Book),
    ):
        try: call()
        except Exception as exc: print(type(adapter).__name__, "->", type(exc).__name__)
```

```text
StdlibAdapter -> DefinitionError
StdlibAdapter -> DefinitionError
MsgspecAdapter -> SyntaxError
MsgspecAdapter -> SyntaxError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`decode` and `convert` take `TypeError` and `NameError` as signs of a type that cannot be built. A `SyntaxError` is neither.

### Context

- **Callers:** `engine/responses.py`, for every body
- **Same fault elsewhere:** adapters.pydantic-02 is the same fault there; `StdlibAdapter` is right
- **Must keep working:** a wrong value is still `ResponseValidationError`
- **Useful:** none

### Fix

Add it to both clauses.

```python
        except (TypeError, NameError, SyntaxError) as exc:
            raise unbuildable(target, exc) from exc
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** a model whose `__post_init__` raises `SyntaxError` itself, as `ast.literal_eval` does for bad text, is reported as a type that cannot be built. Today that error escapes raw
- **Rejected:** none

### Test

In `endpoint/tests/test_adapters.py`, the msgspec section: the model of the script raises `DefinitionError` from `decode` and `convert`.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: named the trade-off for a model that itself raises `SyntaxError`, found by running one.

## adapters.msgspec-04: On the oldest supported msgspec, a huge whole number for a `float` field raises a raw `SystemError`

- Severity: low
- Type: compatibility
- Where: `endpoint/src/endpoint/adapters/msgspec.py:74`, `MsgspecAdapter.convert`
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: adapters.msgspec-01
- Question: none
- Note: none
- Verdict: confirmed

### Problem

`convert` is given a Python integer above about 1.8e308 for a `float`, on msgspec 0.18.4.

- **Actual:** a raw `SystemError` from inside msgspec.
- **Expected:** `ResponseValidationError`, as on newer versions.
- **Who meets it:** no response: JSON and text with the same digits are refused properly. But `10 ** 400` is among the values of `endpoint/tests/test_properties.py`, so the CI job for the oldest versions can fail by chance: 3 of 8 runs did.

### Evidence

```python
import msgspec
from endpoint import MsgspecAdapter

print("msgspec", msgspec.__version__)
try: MsgspecAdapter().convert(10 ** 400, float)
except Exception as exc: print(type(exc).__name__)
```

```text
msgspec 0.18.4
SystemError
```

Python 3.12.10 with msgspec 0.18.4. With 0.23.0, on 3.12 and 3.14, it is `ResponseValidationError`.

### Cause

msgspec 0.18.4 returns a result with an exception still set, which Python reports as `SystemError`. `convert` does not catch it.

### Context

- **Callers:** `engine/responses.py`, after a codec
- **Same fault elsewhere:** `decode` gives `ResponseValidationError` for the same digits
- **Must keep working:** the same number is accepted for `int`, `Decimal` and `float | int`
- **Useful:** msgspec fixed it in a later version

### Fix

Name it beside the other refusals in `convert`.

```python
        except (
            msgspec.ValidationError, RecursionError, SystemError, *REFUSALS,
        ) as exc:
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** raising the oldest supported msgspec for one value nobody sends

### Test

In `endpoint/tests/test_adapters.py`, the msgspec section: `convert(10 ** 400, float)` raises `ResponseValidationError`. It can fail only in the CI job for the oldest versions.

### Verified

- Ran the script on all three: `SystemError` with msgspec 0.18.4, `ResponseValidationError` with 0.23.0.
- Ran the property test for this adapter with the oldest dependencies and no saved examples: 3 of 8 runs failed. Later runs show this `SystemError`, with `10 ** 400` and `float`.
- With the fix the oldest dependencies give `ResponseValidationError` for `float`, `list[float]`, `dict[str, float]` and `float | None`. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the title said a decimal field, but `Decimal` works and only `float` fails. Added how often the property test fails.

## adapters.msgspec-05: `MsgspecAdapter` reports some types it cannot build as a raw error or a bad response

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/msgspec.py:55`, `MsgspecAdapter.decode`; `endpoint/src/endpoint/adapters/msgspec.py:76`, `MsgspecAdapter.convert`
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.msgspec-01
- After: adapters.msgspec-03, adapters.msgspec-04
- Question: none
- Note: Check the type only after a failure. Building it first, as first proposed, let a raw `RecursionError` out for a recursive `type` alias. The second case is the trade-off adapters.msgspec-01 accepted; this replaces it.
- Verdict: confirmed

### Problem

A model has an enum or `Literal` with a whole number above 2**63 - 1, which msgspec does not support, or an annotation that names something its module does not have. Or it uses a recursive alias, such as `type Tree = dict[str, Tree] | int`, which msgspec 0.23.0 cannot build.

- **Actual:** the first raises a raw `NotImplementedError`. The second is a `ResponseValidationError`, which blames the server. The third is a `ResponseDecodingError` from `decode`, saying the body is not valid JSON, and a `ResponseValidationError` from `convert`.
- **Expected:** `DefinitionError`, which the adapter raises for every other type it cannot build, and which `StdlibAdapter` raises for the second. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`".
- **Who meets it:** someone writing a new model, on its first use. It fails visibly, so low.

### Evidence

```python
import json
from dataclasses import dataclass
from enum import IntEnum
from endpoint import MsgspecAdapter, StdlibAdapter

class Big(IntEnum):
    TOP = 2 ** 63

@dataclass
class Row:
    size: Big

@dataclass
class Missing:
    title: "json.Missing"  # a name the module does not have

for adapter in (StdlibAdapter(), MsgspecAdapter()):
    for body, kind in ((b'{"size": 9223372036854775808}', Row), (b'{"title": "Dune"}', Missing)):
        for call in (adapter.decode, lambda body, kind: adapter.convert(json.loads(body), kind)):
            try: print(type(adapter).__name__, "->", call(body, kind))
            except Exception as exc: print(type(adapter).__name__, kind.__name__, "->", type(exc).__name__)
```

```text
StdlibAdapter -> Row(size=<Big.TOP: 9223372036854775808>)
StdlibAdapter -> Row(size=<Big.TOP: 9223372036854775808>)
StdlibAdapter Missing -> DefinitionError
StdlibAdapter Missing -> DefinitionError
MsgspecAdapter Row -> NotImplementedError
MsgspecAdapter Row -> NotImplementedError
MsgspecAdapter Missing -> ResponseValidationError
MsgspecAdapter Missing -> ResponseValidationError
```

The same on Python 3.14 and 3.12 with msgspec 0.23.0, and on 3.12 with 0.18.4. Before this batch the last two were a raw `AttributeError`, and the `NotImplementedError` was the same. The recursive alias, run apart from the script, gives the two errors above with msgspec 0.23.0, and already a `DefinitionError` with 0.18.4.

### Cause

`decode` and `convert` build the type and read the value in one call, in one `try`. An `AttributeError` may come from either, and adapters.msgspec-01 takes it for a bad value. `NotImplementedError` is named in no clause. A `RecursionError` may come from either too, and is taken for a body nested too deeply.

### Context

- **Callers:** `engine/responses.py`, for every body
- **Same fault elsewhere:** `PydanticAdapter` builds first, in a `try` of its own, since adapters.pydantic-01
- **Must keep working:** an ordinary error from `__post_init__` stays `ResponseValidationError`, one nested too deeply stays what it is, and every type that builds today still builds
- **Useful:** `msgspec.json.Decoder(target)` builds a type without reading a value

### Fix

When a value fails with an error the type could have caused, build the type alone to see which was at fault. Nothing changes for a body that is read.

```python
def check_type(target: Any) -> None:
    """Raise `DefinitionError` if msgspec cannot build a type.

    Called once a value has failed, since msgspec builds the type and reads
    the value in one call, and may raise the same error for either.
    """
    import msgspec

    try:
        msgspec.json.Decoder(target)
    except (
        NameError, SyntaxError, NotImplementedError, RecursionError, *REFUSALS,
    ) as exc:
        raise unbuildable(target, exc) from exc
```

In both `decode` and `convert`, call `check_type(target)` first in the clause that names `RecursionError` and in the one that names `REFUSALS` (in `convert` they are one clause), and add this before the `REFUSALS` one:

```python
        except NotImplementedError:
            check_type(target)
            raise
```

- **Tried:** yes, in a scratch copy of 09a7cc9 with the fix of adapters.structure-04. All four msgspec lines become `DefinitionError`. The full suite passes on 3.14 and 3.12, and `endpoint/tests` on the oldest dependencies. ruff, mypy, pyright and the docstring check are clean.
- **Behavior changes:** the class of these errors only. A `NotImplementedError` from `__post_init__` still comes out as it is, as with the other adapters.
- **Trade-offs:** none for a body that is read. One that fails in these clauses costs one more build of the type.
- **Rejected:** building the type first, for every body. It adds one build each time: 1.2 microseconds for a struct, 1.8 for `list[Struct]`, 20 for a `Literal` of 100 texts and 49 for a list of a union of 50 structs, which doubles the work of a small body. It also needs `RecursionError` in its clause, or that error escapes raw. Remembering the types built would avoid the time, but needs a cache that this does not. Also rejected: adding only `NotImplementedError` to the present clause. It leaves the other cases, and blames the type for one raised in `__post_init__`.

### Test

In `endpoint/tests/test_adapters.py`, add both types and a recursive `type` alias to `test_a_type_msgspec_cannot_build_is_a_definition_error`. Add that a `NotImplementedError` from `__post_init__` is not a `DefinitionError`.

### Verified

- Ran the script on 3.14 and 3.12 with msgspec 0.23.0, and on 3.12 with 0.18.4: the output is as shown, and with the fix all four msgspec lines are `DefinitionError`.
- Compared `decode` and `convert` before and after for 117 types and up to 26 values each, 5,733 calls, in the same three environments: recursive, generic, tagged and array-like structs, dataclasses, `TypedDict`, named tuples, aliases, unions, many kinds of dictionary key, `Raw`, and custom classes that need a `dec_hook`. Only the types in **Problem**, and a `Literal` of `2 ** 63`, differ. A custom class behaves as before: the adapter passes no `dec_hook`.
- The fix first proposed, `check_type` before the `try`, made the recursive alias raise a raw `RecursionError` on msgspec 0.23.0, where an `EndpointError` came out before. Replaced it.
- Measured the cost of a build on both versions of msgspec. The 2 microseconds first claimed hold for `list[Struct]` only.
- No question: only types that never worked change. Low stands: it takes an unusual declaration and fails visibly on first use.

## Checked

- **U-90, U-91, U-92** (msgspec parts): real, in adapters.msgspec-01.
