# Module: operations.arguments

- Stage: verified
- File: endpoint/src/endpoint/operations/arguments.py

## operations.arguments-01: Spreading very long or deeply nested bytes raises a raw Python error

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/arguments.py:167-171`, `encode_argument`
- Files: `endpoint/src/endpoint/operations/arguments.py`, `endpoint/tests/test_binding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

Known as U-74. A caller passes `bytes` to a `Query(spread=True)` argument by mistake. Most are refused properly, but a long run of digits or deep nesting lets the JSON parser's own error out.

- **Actual:** `ValueError` (digits) or `RecursionError` (nesting), which `except EndpointError` misses.
- **Expected:** `RequestValidationError`, as the `Raises` of `encode_argument` says and other bytes get.
- **Who meets it:** Only a caller who spreads hostile or broken bytes. Unusual, and it fails visibly.

### Evidence

```python
from typing import Annotated, Any
from endpoint import Client, EndpointError, Query, Resource, mount, operation
from endpoint.testing import MockTransport

class Items(Resource[dict]):
    @operation.get("/")
    def find(self, f: Annotated[Any, Query(spread=True)] = None) -> dict: ...

class Api(Client):
    HOST = "https://a.test"
    @mount(path="/i")
    def items(self) -> Items: ...

api = Api(transport=MockTransport())
for label, value in (("digits", b"9" * 5000), ("nested", b"[" * 100000), ("junk", b"abc")):
    try:
        api.items.find(value)
    except Exception as e:
        print(label, type(e).__name__, isinstance(e, EndpointError))
```

```text
digits ValueError False
nested RecursionError False
junk RequestValidationError True
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both. The fix was also run on httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4 (Python 3.12) with both of those adapters, with the same results.

### Cause

`to_builtins` runs `json.loads` on what the adapter returns (`engine/bodies.py:117`), and `bytes` come back unchanged. `arguments.py:168` catches `JSONDecodeError` and `UnicodeDecodeError` only. The parser also raises a plain `ValueError` past 4,300 digits and `RecursionError` when nested too deep.

### Context

- **Callers:** `plan_call` (`arguments.py`), for every declared call.
- **Same fault elsewhere:** The same on a call, `.pages` and async, and with the Pydantic and msgspec adapters. `bytearray` already raises an Endpoint error.
- **Must keep working:** `test_spread_bytes_that_are_not_json_are_refused_without_their_text`: the error must not hold the bytes, nor have them as its cause or context. An unserialisable dict must still raise `RequestEncodingError` (checked: huge int, unknown object, deep dict).
- **Useful:** Encoding failures of models and mappings are already wrapped as `RequestEncodingError` by the adapter step, which is not a `ValueError`, so the wider `except` catches the parser only.

### Fix

Catch both of the parser's other errors. The `JSONDecodeError` import goes.

```python
    except (ValueError, RecursionError):
        # Both decode errors are ValueErrors.
        fields = None
```

- **Tried:** Yes, in a scratch copy: all three raise `RequestValidationError`; the full suite passes on 3.12 (3023 passed) and 3.14 (3031 passed); ruff, mypy and pyright are clean.
- **Behavior changes:** These two inputs raise `RequestValidationError` instead. So does a custom adapter's own `ValueError` from `encode`, which escapes raw today.
- **Trade-offs:** none
- **Rejected:** Refusing all spread bytes: bytes holding a JSON object are sent as fields today.

### Test

Add `b"9" * 5000` and `b"[" * 100000` to the parameters of `test_spread_bytes_that_are_not_json_are_refused_without_their_text` in `endpoint/tests/test_binding.py`.

### Verified

Ran the script on 3.12 and 3.14. Compared spread models, dicts, bytes and failing serializers under all three adapters before and after, on current and oldest dependencies: nothing that sends today changes. Added the custom adapter case under Behavior changes.

## Checked

- Every problem looked at here became a finding or proved wrong.
