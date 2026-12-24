# Module: adapters.converter

- Stage: verified
- File: endpoint/src/endpoint/adapters/converter.py

## adapters.converter-01: `convert` promises text is read as the declared scalar, and two shipped adapters do not do it

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/converter.py:22`. `ModelConverter.convert` docstring, line 22
- Files: `endpoint/src/endpoint/adapters/converter.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The public protocol says "Return `value` as `target`, text read as the declared scalar." The default `StdlibAdapter` leaves `int`, `float` and `bool` as strings. `DictAdapter` returns everything unchanged. The class docstring says every shipped adapter provides `convert`, so a reader takes the promise to cover them. With XML or CSV and the default adapter, `"false"` arrives in a `bool` field and is truthy. The behaviour is an accepted limit; only this docstring is wrong. It is low because `docs/guides/models.md` lines 16 to 18 state the truth, and the one shipped example that uses XML with `StdlibAdapter` (`nws`) declares only `str` fields.

### Evidence

Same output on Python 3.12 and 3.14.

```python
from dataclasses import dataclass
from endpoint import *

@dataclass
class Row:
    count: int
    ratio: float
    live: bool

value = {"count": "7", "ratio": "1.5", "live": "false"}
for adapter in (StdlibAdapter(), AdapterRegistry(), DictAdapter()):
    print(type(adapter).__name__, adapter.convert(value, Row))
```

```
StdlibAdapter Row(count='7', ratio='1.5', live='false')
AdapterRegistry Row(count='7', ratio='1.5', live='false')
DictAdapter {'count': '7', 'ratio': '1.5', 'live': 'false'}
```

`PydanticAdapter` and `MsgspecAdapter`, given the same values, return `count=7 ratio=1.5 live=False`. `StdlibAdapter` does read some text: `Decimal` and `date` are built from strings.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/converter.py:21-23`:

```python
    def convert(self, value: Any, target: Any) -> Any:
        """Return `value` as `target`, text read as the declared scalar.

```

### Context

- **Callers:** `ModelConverter` is used at `endpoint/src/endpoint/adapters/registry.py:99`, `endpoint/src/endpoint/engine/responses.py:150`. Found by searching for the name.

### Fix

Docstring only.

```python
    def convert(self, value: Any, target: Any) -> Any:
        """Return `value` as `target`.

        A text format gives every scalar as text. Whether it is read as
        the declared type is the adapter's choice: `StdlibAdapter`
        leaves an `int`, `float` or `bool` as the string it was.

        Raises
```

**Trade-offs and behavior changes:**

No behaviour or signature change. The protocol no longer asks a user's own adapter to read text as scalars; no code checks or relies on that. In a copy with only this change: `tests` 1603 passed, 1 skipped (3.14); ruff and mypy clean; `lint_docs.py` clean on the module.

### Test

None can check the wording. The behaviour it describes is what `docs/guides/models.md` already states.

### Verified

confirmed -- outputs reproduced on 3.12 and 3.14; `docs/guides/models.md` states the behaviour, so only the docstring is wrong

## Considered

- `Raises` names only `ResponseValidationError`, but `AdapterRegistry.convert` and `StdlibAdapter` can raise `DefinitionError`. That is a mistake in the declaration, not a bad value, and `ResponseAdapter.decode` documents the same way.
- `ModelConverter` is separate from `ResponseAdapter` although every shipped adapter has both. A user's adapter may be JSON only: `docs/guides/extending.md` says `convert` is needed only for other formats, and tests cover an adapter without it (`test_formats.py` line 346, `test_adapters.py` line 229).
- `runtime_checkable` only checks that an attribute named `convert` exists, not its signature. Type checkers cover the signature, and the two callers (`engine/responses.py` line 150, `adapters/registry.py` line 99) only need to tell "has `convert`" from "has not".
- The two callers raise different errors for a missing `convert`. Already recorded as errors.configuration-E1 (now adapters.registry-01), against `adapters.registry`.

Every mutation tried is in `../original/modules/adapters.converter.md`.

## Minor

- none

## Unproven

- none
