---
id: CONTRACT-0063
title: "`MsgspecAdapter` reports some types it cannot build as a raw error or a bad response"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/msgspec.py:55"
symbol: "MsgspecAdapter.decode"
files:
  - "src/endpoint/adapters/msgspec.py"
  - "tests/test_adapters.py"
depends:
  - "BUG-0133"
after:
  - "CONTRACT-0062"
  - "COMPATIBILITY-0002"
known_as:
  - "HUNT-002/adapters.msgspec-05"
question: ""
answer: ""
note: "Check the type only after a failure. Building it first, as first proposed, let a raw `RecursionError` out for a recursive `type` alias. The second case is the trade-off adapters.msgspec-01 accepted; this replaces it."
commits:
  - "bcc0e05c62af8244cfb7f892d25e43b891ed47d9"
duplicate_of: ""
---

## Problem

A model has an enum or `Literal` with a whole number above 2**63 - 1, which msgspec does not support, or an annotation that names something its module does not have. Or it uses a recursive alias, such as `type Tree = dict[str, Tree] | int`, which msgspec 0.23.0 cannot build.

- **Actual:** the first raises a raw `NotImplementedError`. The second is a `ResponseValidationError`, which blames the server. The third is a `ResponseDecodingError` from `decode`, saying the body is not valid JSON, and a `ResponseValidationError` from `convert`.
- **Expected:** `DefinitionError`, which the adapter raises for every other type it cannot build, and which `StdlibAdapter` raises for the second. `endpoint/docs/guides/errors.md:3` says "Every exception derives from `EndpointError`".
- **Who meets it:** someone writing a new model, on its first use. It fails visibly, so low.

## Evidence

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

## Cause

`decode` and `convert` build the type and read the value in one call, in one `try`. An `AttributeError` may come from either, and adapters.msgspec-01 takes it for a bad value. `NotImplementedError` is named in no clause. A `RecursionError` may come from either too, and is taken for a body nested too deeply.

## Context

- **Callers:** `engine/responses.py`, for every body
- **Same fault elsewhere:** `PydanticAdapter` builds first, in a `try` of its own, since adapters.pydantic-01
- **Must keep working:** an ordinary error from `__post_init__` stays `ResponseValidationError`, one nested too deeply stays what it is, and every type that builds today still builds
- **Useful:** `msgspec.json.Decoder(target)` builds a type without reading a value

Legacy HUNT-002/adapters.msgspec-05 · local/endpoint/hunts/002/findings.md:86 · local/endpoint/hunts/002/modules/adapters.msgspec.md:363

`endpoint/src/endpoint/adapters/msgspec.py:55`, `MsgspecAdapter.decode`; `endpoint/src/endpoint/adapters/msgspec.py:76`, `MsgspecAdapter.convert`

Baseline 6d97b68b0d02. Recorded outcome open.

Candidate paths src/endpoint/adapters/msgspec.py, tests/test_adapters.py

## Fix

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

## Test

In `endpoint/tests/test_adapters.py`, add both types and a recursive `type` alias to `test_a_type_msgspec_cannot_build_is_a_definition_error`. Add that a `NotImplementedError` from `__post_init__` is not a `DefinitionError`.

## Verified

- Ran the script on 3.14 and 3.12 with msgspec 0.23.0, and on 3.12 with 0.18.4: the output is as shown, and with the fix all four msgspec lines are `DefinitionError`.
- Compared `decode` and `convert` before and after for 117 types and up to 26 values each, 5,733 calls, in the same three environments: recursive, generic, tagged and array-like structs, dataclasses, `TypedDict`, named tuples, aliases, unions, many kinds of dictionary key, `Raw`, and custom classes that need a `dec_hook`. Only the types in **Problem**, and a `Literal` of `2 ** 63`, differ. A custom class behaves as before: the adapter passes no `dec_hook`.
- The fix first proposed, `check_type` before the `try`, made the recursive alias raise a raw `RecursionError` on msgspec 0.23.0, where an `EndpointError` came out before. Replaced it.
- Measured the cost of a build on both versions of msgspec. The 2 microseconds first claimed hold for `list[Struct]` only.
- No question: only types that never worked change. Low stands: it takes an unusual declaration and fails visibly on first use.

2026-12-25. A fresh Opus checker passed it on Python 3.12.10, 3.14.3, the oldest dependencies and seven Pydantic versions between. With the source reverted 3 tests fail. About 2000 decode and convert calls changed only for types that cannot be built. Integrated baseline at f086894a4fc025ee464985b085a3e11b822cfc4c: 3729 passed, 22 skipped, 2 xfailed on 3.12.10; 3750 passed, 1 skipped, 2 xfailed on 3.14.3; ruff, mypy, pyright and docstrings clean.
