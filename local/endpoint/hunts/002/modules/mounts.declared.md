# Module: mounts.declared

- Stage: verified
- File: endpoint/src/endpoint/mounts/declared.py

## mounts.declared-01: A mount that fixes a value to `None` over one already set raises the wrong kind of error

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/mounts/declared.py:218`, `Mount.__get__`
- Files: `endpoint/src/endpoint/mounts/declared.py`, `endpoint/tests/test_layers.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A nested mount fixes a path value to `None`, `""` or `".."`, where an outer one has already set it.

- **Actual:** `RequestValidationError` about text, which names neither the mount nor the parameter.
- **Expected:** the `DefinitionError` that any other second value gives, which `Raises` promises.
- **Who meets it:** nobody realistic: it takes a second mount for the same name, with a value that has no path text, or `bind(shelf=None)` above a mount that fixes `shelf`.

### Evidence

```python
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport

class Pages(Resource):
    @operation.get("/x")
    def find(self) -> int: ...

class Shelf(Resource):
    @mount("/pages", shelf="b")
    def other(self) -> Pages: ...
    @mount("/pages", shelf=None)
    def empty(self) -> Pages: ...

class Api(Client):
    @mount("/{shelf}")
    def shelf(self) -> Shelf: ...

shelf = Api("https://h.test", transport=MockTransport()).shelf.bind(shelf="a")
for name in ("other", "empty"):
    try: getattr(shelf, name)
    except Exception as exc: print(type(exc).__name__, "|", exc)
```

```text
DefinitionError | @mount 'other' fixes shelf to 'b', but 'a' is already bound above it
RequestValidationError | a value of type NoneType has no text form; pass text, or set encoder= on its marker
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`__get__` compares the two with `same_segment`, which raises for a value with no text.

### Context

- **Callers:** reading any mount
- **Same fault elsewhere:** `BaseComponent.bind` had the same fault and catches it (`components/base.py:170`)
- **Must keep working:** two equal values are accepted
- **Useful:** the `try` in `bind`

### Fix

Use the same `try` as `bind`, and import `RequestValidationError` from `endpoint.errors`.

```python
            if name not in bound:
                continue
            try:
                same = same_segment(bound[name], value)
            except RequestValidationError:  # It has no text to compare.
                same = False
            if not same:
```

- **Tried:** yes, with every other fix proposed for the entries added after the first sweep in one scratch copy: the script shows the expected result, the full suite passes on 3.14 (3039 passed) and 3.12 (3031 passed), and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_layers.py`: the second mount of the script raises `DefinitionError` naming the mount and the parameter.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Also `""`, `".."` and a bound `None`: each raised `RequestValidationError` and raises `DefinitionError` with the fix, while equal values are still accepted. Added the missing import and the `bind` route. The full suite passes with the fix.

## Checked

- U-75: it is true that no test calls `bind` on a child of a fixed mount and expects a refusal, but the behavior cannot break unnoticed. The child is refused only through the `fixed` set it inherits, and dropping it (`fixed = obj.fixed` to `frozenset()`, or `fixed | statics` to `statics`) fails 4 tests each on 3.12 and 3.14: three `test_binding_a_fixed_value_again_counts_the_same_mount` and the congress `test_no_operation_is_left_uncalled`. The refusal itself is held by `test_a_static_binding_cannot_be_rebound`. Run again while verifying: both mutations fail the same 4 tests on 3.12 and 3.14.
